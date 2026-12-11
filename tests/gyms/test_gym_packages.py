"""Structural requirements every built-in gym must meet (spec §8, §20)."""

from __future__ import annotations

import pytest
from rlgym_agent import static_checks
from rlgym_agent.gymcheck import BUILTIN_MIN_ROWS
from rlgym_envruntime import describe_schema, integrity_problems, sqlite_session, state_hash

from ._params import GYM_IDS, PACKAGES, REQUIRED_GYMS


@pytest.mark.parametrize("gym_id", REQUIRED_GYMS)
def test_required_gym_is_shipped(gym_id: str) -> None:
    assert gym_id in PACKAGES, f"built-in gym {gym_id!r} is missing from packages/gyms"


@pytest.mark.parametrize("gym_id", GYM_IDS)
def test_static_checks_pass(gym_id: str) -> None:
    failed = [f"{c.label}: {c.detail}" for c in static_checks(PACKAGES[gym_id], strict=True) if c.status != "pass"]
    assert failed == []


@pytest.mark.parametrize("gym_id", GYM_IDS)
def test_every_tool_is_implemented(gym_id: str) -> None:
    package = PACKAGES[gym_id]
    implementations = package.load_implementations()
    assert sorted(implementations) == sorted(package.registry.names())


@pytest.mark.parametrize("gym_id", GYM_IDS)
def test_seed_is_realistic_sound_and_deterministic(gym_id: str, session_manager, tmp_path) -> None:
    package = PACKAGES[gym_id]
    template = session_manager.template_path(package)
    assert integrity_problems(template) == []
    with sqlite_session(template, read_only=True) as db:
        schema = describe_schema(db, with_counts=True)
        first_hash = state_hash(db)
    total = sum(int(t.row_count or 0) for t in schema.tables)
    assert total >= BUILTIN_MIN_ROWS, f"{gym_id} seeds only {total} rows"
    for table in package.manifest.database.required_tables:
        assert schema.table(table) is not None, f"required table {table} is missing"

    # Building the database again from scratch yields the identical logical state.
    from rlgym_envruntime import build_template

    rebuilt = build_template(package, tmp_path / "rebuilt.sqlite")
    with sqlite_session(rebuilt, read_only=True) as db:
        assert state_hash(db) == first_hash


@pytest.mark.parametrize("gym_id", GYM_IDS)
def test_tasks_reference_existing_tools_and_carry_collateral_checks(gym_id: str) -> None:
    package = PACKAGES[gym_id]
    names = set(package.registry.names())
    for task in package.oracle_tasks():
        assert task.oracle_solution, f"{task.id} has no oracle solution"
        assert {a.tool_name for a in task.oracle_solution} <= names, f"{task.id} uses unknown tools"
        assert task.collateral_verifiers(), f"{task.id} has no collateral-damage check"
        assert task.gym.id == gym_id and task.gym.version == package.version


@pytest.mark.parametrize("gym_id", GYM_IDS)
def test_views_are_read_only_queries(gym_id: str, session_manager) -> None:
    from rlgym_envruntime import assert_read_only_sql

    package = PACKAGES[gym_id]
    template = session_manager.template_path(package)
    with sqlite_session(template, read_only=True) as db:
        for view in package.views:
            if view.sql:
                assert_read_only_sql(view.sql, db.dialect)
                db.query(f"SELECT * FROM ({view.sql}) LIMIT 1")
            else:
                assert db.has_table(view.base_table), f"view {view.id}: unknown table {view.base_table}"
