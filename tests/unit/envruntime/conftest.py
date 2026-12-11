"""Fixtures for the environment-runtime tests.

Hermetic by construction: the registry holds only the Helpdesk reference gym and the faulty fixture
gym (never the whole ``packages/gyms`` directory), and all state lives under pytest's tmp dirs.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from envruntime_support import FAULTY_DIR, HELPDESK_DIR, load
from rlgym_envruntime import Environment, EnvManager, GymPackage, GymRegistry


@pytest.fixture(scope="session")
def faulty_package() -> GymPackage:
    return load(FAULTY_DIR)


@pytest.fixture(scope="session")
def helpdesk_package() -> GymPackage:
    return load(HELPDESK_DIR)


@pytest.fixture(scope="session")
def faulty_registry(faulty_package: GymPackage) -> GymRegistry:
    registry = GymRegistry(None, None)
    registry.add(faulty_package)
    return registry


@pytest.fixture(scope="session")
def shared_manager(faulty_registry: GymRegistry, tmp_path_factory: pytest.TempPathFactory) -> EnvManager:
    """One data directory per test process: templates and snapshots are built once and reused."""
    return EnvManager(tmp_path_factory.mktemp("envruntime-data"), faulty_registry)


@pytest.fixture(scope="session")
def helpdesk_manager(helpdesk_package: GymPackage, tmp_path_factory: pytest.TempPathFactory) -> EnvManager:
    registry = GymRegistry(None, None)
    registry.add(helpdesk_package)
    return EnvManager(tmp_path_factory.mktemp("envruntime-helpdesk"), registry)


@pytest.fixture()
def fresh_manager(faulty_registry: GymRegistry, tmp_path: Path) -> EnvManager:
    """A manager over an empty data directory of its own (for tests that inspect the directory)."""
    return EnvManager(tmp_path / "data", faulty_registry)


@pytest.fixture()
def make_env(shared_manager: EnvManager) -> Iterator[Callable[..., Environment]]:
    """``make_env(manager=None, gym="faulty", **create_kwargs)`` → a new, not yet reset instance (cleaned up)."""
    created: list[tuple[EnvManager, Environment]] = []

    def factory(manager: EnvManager | None = None, gym: str | None = None, **kwargs: Any) -> Environment:
        owner = manager or shared_manager
        env = owner.create(gym or owner.registry.ids()[0], **kwargs)
        created.append((owner, env))
        return env

    yield factory
    for owner, env in created:
        try:
            env.close()
        finally:
            if env.instance_id and owner.exists(env.instance_id):
                owner.delete(env.instance_id)


@pytest.fixture()
def env(make_env: Callable[..., Environment]) -> Environment:
    """A faulty-gym instance that has been reset with seed 0 and default settings."""
    instance = make_env()
    instance.reset(seed=0)
    return instance
