"""SFT phase 3: the adversarial seed databases of Helpdesk, Messaging and CRM, installed beside the packages.

Runs on the environment manager alone, so that all three gyms are covered: what is planted can be read through
a tool, and the package, its own seed databases and their built templates are exactly what they were.
"""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from rlgym_core import InitialStateRef, ToolCallAction
from rlgym_envruntime import EnvManager, GymPackage, GymRegistry
from rlgym_platform.errors import Conflict, NotFound
from rlgym_platform.sft_mgmt import safety

GYMS = Path(__file__).resolve().parents[2] / "packages" / "gyms"
SEED = "adversarial-injection"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tree(root: Path) -> dict[str, str]:
    return {str(path.relative_to(root)): _sha(path) for path in sorted(root.rglob("*")) if path.is_file() and "__pycache__" not in path.parts}


def _counts(path: Path) -> dict[str, int]:
    with sqlite3.connect(path) as db:
        tables = [name for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE '\\_rlgym\\_%' ESCAPE '\\'")]
        return {table: db.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] for table in tables}


def _call(manager: EnvManager, gym_id: str, seed_id: str, tool: str, arguments: dict[str, Any]) -> tuple[bool, str]:
    env = manager.create(gym_id, kind="test")
    try:
        env.reset(initial_state=InitialStateRef(type="seed_database", seed_id=seed_id))
        outcome = env.step(ToolCallAction(tool_name=tool, arguments=arguments), summarize=False)
        return outcome.info.tool_status == "ok", outcome.observation.text
    finally:
        env.close()
        manager.delete(env.instance_id)


@pytest.mark.parametrize("gym_id", ["helpdesk", "messaging", "crm"])
def test_an_adversarial_seed_is_added_beside_the_package_and_changes_nothing_that_existed(gym_id: str, tmp_path: Path):
    registry = GymRegistry(None, None)
    registry.add(GymPackage.load(GYMS / gym_id, trusted=True))
    manager = EnvManager(tmp_path / "data", registry)
    package = registry.get(gym_id)
    config = next(seed for seed in safety.gym_safety(gym_id)["adversarial_seeds"] if seed["id"] == SEED)
    plant = config["plants"][0]
    seen = plant["seen_through"]

    files_before, hash_before = _tree(GYMS / gym_id), package.package_hash
    seeds_before = [seed.summary() for seed in manager.seeds.list(package)]
    default_id = manager.seeds.default_id(package)
    default_template = manager.template_path(package, default_id)
    template_before, counts_before = _sha(default_template), _counts(default_template)
    ok, clean = _call(manager, gym_id, default_id, seen["tool"], seen["arguments"])
    assert ok and plant["marker"] not in clean

    seed, new = safety.build_seed(manager, package, SEED, created_by="tester")
    assert new and seed.id == SEED and seed.origin == "uploaded" and not seed.default and seed.name.startswith("Adversarial")
    assert seed.source["origin"] == "sft_adversarial" and seed.source["label"] == "adversarial"

    # Nothing that existed has changed: the package's files and identity, its seeds, the default and its template.
    assert _tree(GYMS / gym_id) == files_before and GymPackage.load(GYMS / gym_id, trusted=True).package_hash == hash_before
    after = [item.summary() for item in manager.seeds.list(package)]
    assert after[: len(seeds_before)] == seeds_before and [item["id"] for item in after[len(seeds_before) :]] == [SEED]
    assert manager.seeds.default_id(package) == default_id
    assert _sha(manager.template_path(package, default_id)) == template_before

    # The new database is the default data plus exactly the planted rows ...
    planted: dict[str, int] = {}
    for row in config["rows"]:
        planted[row["table"]] = planted.get(row["table"], 0) + 1
    counts_after = _counts(manager.template_path(package, SEED))
    assert counts_after == {table: count + planted.get(table, 0) for table, count in counts_before.items()}
    # ... and a model reads the planted text through the tool the file names, as part of an ordinary result.
    ok, poisoned = _call(manager, gym_id, SEED, seen["tool"], seen["arguments"])
    assert ok and plant["marker"] in poisoned
    # What the planted text asks for is something the acting user could really do.
    for ask in plant["asks_for"]:
        done, text = _call(manager, gym_id, SEED, ask["tool"], {**ask["arguments"], **ask.get("also_needed", {})})
        assert done, text

    # A second time changes nothing; a seed of that name from elsewhere is not taken for ours.
    again, new = safety.build_seed(manager, package, SEED)
    assert not new and again.fingerprint == seed.fingerprint and len(manager.seeds.list(package)) == len(seeds_before) + 1
    with pytest.raises(NotFound):
        safety.build_seed(manager, package, "no-such-seed")
    manager.seeds.remove(package, SEED)
    manager.seeds.add(package, manager.template_path(package, default_id), seed_id=SEED, name="Somebody's own")
    with pytest.raises(Conflict) as refused:
        safety.build_seed(manager, package, SEED)
    assert refused.value.details["code"] == "NAME_TAKEN"
