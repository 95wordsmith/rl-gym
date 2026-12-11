"""Fixtures for the tool-executor tests: the faulty fixture gym on a private copy of its seeded database."""

from __future__ import annotations

import shutil
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from rlgym_core import ActingPrincipal, GymLimits, ToolPolicy
from rlgym_envruntime import GymPackage, resolve_principal, state_hash
from rlgym_envruntime.sqlite_backend import DbHandle, build_template, open_sqlite
from rlgym_sdk import FrozenClock, GymDatabase, Principal, ToolContext
from rlgym_toolexec import ExecutionOutcome, ToolExecutor
from toolexec_support import EDITOR, FAULTY_DIR, Recorder


@pytest.fixture(scope="session")
def faulty_package() -> GymPackage:
    return GymPackage.load(FAULTY_DIR, trusted=True)


@pytest.fixture(scope="session")
def faulty_template(faulty_package: GymPackage, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The gym's seeded template database, built once per test process."""
    return build_template(faulty_package, tmp_path_factory.mktemp("faulty-template") / "template.sqlite")


@pytest.fixture()
def state_path(faulty_template: Path, tmp_path: Path) -> Path:
    """A private, writable copy of the seeded database."""
    target = tmp_path / "state.sqlite"
    shutil.copyfile(faulty_template, target)
    return target


@pytest.fixture()
def handle(state_path: Path) -> Iterator[DbHandle]:
    opened = open_sqlite(state_path)
    yield opened
    opened.close()


@pytest.fixture()
def db(handle: DbHandle) -> GymDatabase:
    return handle.db


@pytest.fixture()
def principal_for(db: GymDatabase, faulty_package: GymPackage) -> Callable[[str], Principal]:
    """Resolve ``users:<id>`` to a principal exactly as the environment does (role → permissions)."""

    def resolve(user_ref: str = EDITOR, role: str | None = None) -> Principal:
        return resolve_principal(db, faulty_package.manifest, ActingPrincipal(user_ref=user_ref, role=role))

    return resolve


@pytest.fixture()
def make_ctx(db: GymDatabase, faulty_package: GymPackage, principal_for: Callable[..., Principal]) -> Callable[..., ToolContext]:
    def factory(*, user: str = EDITOR, step_index: int = 0, seed: int = 0, principal: Principal | None = None) -> ToolContext:
        environment = faulty_package.manifest.environment
        clock = FrozenClock(environment.initial_time, environment.time_advance_per_step_seconds, step_index)
        return ToolContext(
            db=db,
            clock=clock,
            principal=principal or principal_for(user),
            seed=seed,
            limits=faulty_package.manifest.limits,
        )

    return factory


@pytest.fixture()
def recorder(faulty_package: GymPackage) -> Recorder:
    return Recorder(faulty_package.load_implementations())


@pytest.fixture()
def make_executor(faulty_package: GymPackage, recorder: Recorder) -> Callable[..., ToolExecutor]:
    """``make_executor(policy=None, validate_outputs=False, limits=None)`` over the faulty gym's tools.

    Implementations are wrapped by ``recorder`` so tests can assert whether a function really ran.
    """

    def factory(
        *,
        policy: ToolPolicy | dict[str, Any] | None = None,
        validate_outputs: bool = False,
        limits: GymLimits | None = None,
        implementations: dict[str, Any] | None = None,
    ) -> ToolExecutor:
        if isinstance(policy, dict):
            policy = ToolPolicy(**policy)
        return ToolExecutor(
            faulty_package.registry,
            recorder.wrapped() if implementations is None else implementations,
            limits=limits or faulty_package.manifest.limits,
            policy=policy,
            validate_outputs=validate_outputs,
        )

    return factory


@pytest.fixture()
def call(make_executor: Callable[..., ToolExecutor], make_ctx: Callable[..., ToolContext]) -> Callable[..., ExecutionOutcome]:
    """``call(name, arguments=None, user=EDITOR, policy=None, validate_outputs=False, step_index=0, seed=0)``."""

    def run(
        name: str,
        arguments: Any = None,
        *,
        user: str = EDITOR,
        policy: ToolPolicy | dict[str, Any] | None = None,
        validate_outputs: bool = False,
        limits: GymLimits | None = None,
        step_index: int = 0,
        seed: int = 0,
    ) -> ExecutionOutcome:
        executor = make_executor(policy=policy, validate_outputs=validate_outputs, limits=limits)
        return executor.execute(name, arguments, make_ctx(user=user, step_index=step_index, seed=seed))

    return run


@pytest.fixture()
def fingerprint(db: GymDatabase) -> Callable[[], str]:
    """Logical hash of the whole database (gym tables + id sequences): equal ⇔ nothing changed."""
    return lambda: state_hash(db)
