"""Sandbox tests need a running Docker daemon and the ``rlgym-sandbox`` image.

    make test-sandbox        (or: uv run python scripts/dev.py test-sandbox)

Without Docker every test in this directory is skipped with the reason shown; they are never reported as
passed. Build the image with ``docker build -f sandbox/image/Dockerfile -t rlgym-sandbox:latest .``.

``RLGYM_TEST_SANDBOX_IMAGE`` names another image to test, so the current code can be checked under its own
tag without replacing the image a running installation uses.
"""

from __future__ import annotations

import io
import os
import sqlite3
import zipfile
from pathlib import Path

import pytest
from platform_fixtures import *  # noqa: F401,F403 - shared platform fixtures
from platform_fixtures import REPO_ROOT
from rlgym_sandbox_runner import DockerSandbox

IMAGE = os.environ.get("RLGYM_TEST_SANDBOX_IMAGE") or "rlgym-sandbox:latest"
EXAMPLE_GYM = REPO_ROOT / "examples" / "gym-package" / "todo_list"


def _sandbox_status() -> dict:
    try:
        return DockerSandbox(IMAGE).status()
    except Exception as exc:  # noqa: BLE001
        return {"docker": False, "image_present": False, "detail": str(exc)}


_STATUS = _sandbox_status()


def pytest_collection_modifyitems(config, items):
    if _STATUS.get("docker") and _STATUS.get("image_present"):
        return
    reason = "sandbox unavailable: " + (_STATUS.get("detail") or (f"image {IMAGE} is not built" if _STATUS.get("docker") else "Docker is not running"))
    for item in items:
        if "tests/sandbox" in item.nodeid.replace("\\", "/"):
            item.add_marker(pytest.mark.skip(reason=reason))


@pytest.fixture(scope="session")
def sandbox() -> DockerSandbox:
    return DockerSandbox(IMAGE)


@pytest.fixture
def settings_overrides() -> dict:
    return {"sandbox_local_docker": True, "sandbox_image": IMAGE}


@pytest.fixture(scope="session")
def empty_db(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("sbx") / "empty.sqlite"
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT)")
    connection.execute("INSERT INTO notes (body) VALUES ('hello')")
    connection.commit()
    connection.close()
    return path


def zip_directory(root: Path, *, replace: dict[str, str | bytes] | None = None, extra: dict[str, str | bytes] | None = None) -> bytes:
    """ZIP a package directory, optionally replacing or adding files (for hostile variants)."""
    buffer = io.BytesIO()
    replace = dict(replace or {})
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(root.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            name = path.relative_to(root).as_posix()
            archive.writestr(name, replace.pop(name) if name in replace else path.read_bytes())
        for name, content in {**replace, **(extra or {})}.items():
            archive.writestr(name, content)
    return buffer.getvalue()


@pytest.fixture(scope="session")
def example_zip() -> bytes:
    return zip_directory(EXAMPLE_GYM)
