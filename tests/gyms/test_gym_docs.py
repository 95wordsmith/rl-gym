"""The handbook's gym reference pages are generated from the gym packages and must not fall behind them."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

from ._params import GYM_IDS, PACKAGES

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def generator():
    spec = importlib.util.spec_from_file_location("gen_gym_docs", REPO / "scripts" / "gen_gym_docs.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def pages(generator) -> dict[Path, str]:
    return generator.generate()


def test_every_gym_has_an_up_to_date_reference_page(generator, pages) -> None:
    assert sorted(path.name for path in pages) == sorted([f"{gym_id}.md" for gym_id in GYM_IDS] + ["README.md"])
    stale = [path.name for path, text in pages.items() if not path.is_file() or path.read_text(encoding="utf-8") != text]
    assert stale == [], "run: uv run python scripts/gen_gym_docs.py"
    assert sorted(path.name for path in generator.OUT_DIR.glob("*.md")) == sorted(path.name for path in pages), "a page exists for a gym that is gone"


@pytest.mark.parametrize("gym_id", GYM_IDS)
def test_a_reference_page_states_the_facts_of_its_gym(gym_id: str, generator, pages) -> None:
    package = PACKAGES[gym_id]
    text = pages[generator.OUT_DIR / f"{gym_id}.md"]
    for name in package.registry.names():
        assert f"| `{name}` |" in text, f"tool {name} is missing from the page"
    for seed in package.manifest.database.seed_databases():
        assert f"| `{seed.id}` |" in text, f"seed database {seed.id} is missing from the page"
    assert f"| Tool test cases | {len(package.tool_cases()):,} |" in text
    assert f"| Ready-made tasks | {len(package.oracle_tasks())} |" in text
    # A gym that was reconstructed from published definitions must say so, and one that was not must not.
    imported = (package.root / "import.json").is_file()
    assert ("How each tool behaves was reconstructed" in text) is imported


def test_the_handbook_in_the_application_is_up_to_date() -> None:
    """The application shows a prepared copy of `docs/handbook`: it has to follow every change of a chapter."""
    spec = importlib.util.spec_from_file_location("gen_web_handbook", REPO / "scripts" / "gen_web_handbook.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.main(["--check"]) == 0, "run: uv run python scripts/gen_web_handbook.py"


def test_links_between_handbook_pages_resolve() -> None:
    """Every relative link in the handbook points at a file that exists (and at a heading that exists, when it names one)."""
    handbook = REPO / "docs" / "handbook"

    def anchors(path: Path) -> set[str]:
        found = set()
        for line in path.read_text(encoding="utf-8").splitlines():
            heading = re.match(r"#{1,6}\s+(.*)", line)
            if heading:
                slug = re.sub(r"[^\w\- ]", "", heading.group(1).strip().lower()).replace(" ", "-")
                found.add(slug)
        return found

    broken: list[str] = []
    for page in sorted(handbook.rglob("*.md")):
        text = re.sub(r"```.*?```", "", page.read_text(encoding="utf-8"), flags=re.DOTALL)
        for target in re.findall(r"\]\(([^)\s]+)\)", text):
            if re.match(r"[a-z]+:", target):
                continue  # http:, https:, mailto:
            file_part, _, anchor = target.partition("#")
            destination = (page.parent / file_part).resolve() if file_part else page
            if not destination.exists():
                broken.append(f"{page.relative_to(REPO).as_posix()}: {target} (no such file)")
            elif anchor and destination.suffix == ".md" and anchor not in anchors(destination):
                broken.append(f"{page.relative_to(REPO).as_posix()}: {target} (no such heading)")
    assert broken == []
