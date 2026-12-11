"""Shared fixtures. The engine tests need no services: every test gets its own temporary data directory."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
GYMS_DIR = REPO_ROOT / "packages" / "gyms"
FIXTURE_GYMS_DIR = Path(__file__).resolve().parent / "fixtures" / "gyms"

os.environ.setdefault("PYTHONUTF8", "1")
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from rlgym_envruntime import EnvManager, GymRegistry  # noqa: E402


@pytest.fixture(scope="session")
def registry() -> GymRegistry:
    """Built-in gyms (trusted)."""
    return GymRegistry(GYMS_DIR, None)


@pytest.fixture(scope="session")
def session_manager(registry: GymRegistry, tmp_path_factory: pytest.TempPathFactory) -> EnvManager:
    """One data directory per test session/worker so gym templates are built once."""
    return EnvManager(tmp_path_factory.mktemp("rlgym-data"), registry)


@pytest.fixture()
def manager(registry: GymRegistry, tmp_path: Path, session_manager: EnvManager) -> EnvManager:
    """Fresh data directory per test, sharing the session's already-built templates."""
    fresh = EnvManager(tmp_path / "data", registry)
    fresh.templates_dir = session_manager.templates_dir
    return fresh


@pytest.fixture()
def env(manager: EnvManager):
    """A not-yet-reset Helpdesk environment that is cleaned up afterwards."""
    instance = manager.create("helpdesk", kind="test")
    try:
        yield instance
    finally:
        instance.close()
        manager.delete(instance.instance_id)
