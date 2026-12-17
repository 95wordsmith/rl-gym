"""Structural requirements every built-in gym must meet (spec §8, §20)."""

from __future__ import annotations

import re
import shutil

import pytest
from rlgym_agent import static_checks
from rlgym_agent.gymcheck import BUILTIN_MIN_ROWS
from rlgym_envruntime import GymPackage, describe_schema, integrity_problems, sqlite_session, state_hash
from rlgym_envruntime.package import compute_package_hash

from ._params import GYM_IDS, IMPORTED_GYMS, PACKAGES, REQUIRED_GYMS, seed_params


@pytest.mark.parametrize("gym_id", REQUIRED_GYMS + IMPORTED_GYMS)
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


@pytest.mark.parametrize(("gym_id", "seed_id"), seed_params(), ids=lambda value: str(value))
def test_seed_is_realistic_sound_and_deterministic(gym_id: str, seed_id: str, session_manager, tmp_path) -> None:
    package = PACKAGES[gym_id]
    seed = session_manager.seed(package, seed_id)
    template = session_manager.template_path(package, seed_id)
    assert integrity_problems(template) == []
    with sqlite_session(template, read_only=True) as db:
        schema = describe_schema(db, with_counts=True)
        first_hash = state_hash(db)
    total = sum(int(t.row_count or 0) for t in schema.tables)
    # The size requirement (spec §8) is about the database a gym starts with by default; a gym may
    # also ship smaller alternative databases, which only have to be sound and non-empty.
    minimum = BUILTIN_MIN_ROWS if seed_id == package.manifest.database.default_seed().id else 1
    assert total >= minimum, f"{gym_id}/{seed_id} seeds only {total} rows"
    for table in package.manifest.database.required_tables:
        assert schema.table(table) is not None, f"required table {table} is missing"

    # Building the database again from scratch yields the identical logical state.
    from rlgym_envruntime import build_template

    rebuilt = build_template(package, tmp_path / "rebuilt.sqlite", seed)
    with sqlite_session(rebuilt, read_only=True) as db:
        assert state_hash(db) == first_hash


@pytest.mark.parametrize(("gym_id", "seed_id"), seed_params(), ids=lambda value: str(value))
def test_every_seed_database_resets_to_a_usable_episode(gym_id: str, seed_id: str, session_manager) -> None:
    """Each seed database starts an episode: a user to act as is found and the clock is the seed's own."""
    from rlgym_core import InitialStateRef

    package = PACKAGES[gym_id]
    seed = session_manager.seed(package, seed_id)
    env = session_manager.create(gym_id, kind="test")
    try:
        env.reset(initial_state=InitialStateRef(type="seed_database", seed_id=seed_id))
        assert env.principal.user_id
        assert env.status.initial_time == (seed.initial_time or package.manifest.environment.initial_time)
        assert env.tool_specs()
    finally:
        env.close()
        session_manager.delete(env.instance_id)


def test_gyms_with_several_seed_databases_declare_exactly_one_default() -> None:
    several = {gym_id: PACKAGES[gym_id].manifest.database.seed_databases() for gym_id in GYM_IDS}
    assert {gym_id for gym_id, seeds in several.items() if len(seeds) > 1} >= {"jibble", "freshdesk"}
    for gym_id, seeds in several.items():
        assert len({seed.id for seed in seeds}) == len(seeds), f"{gym_id}: duplicate seed ids"
        assert PACKAGES[gym_id].manifest.database.default_seed().id in {seed.id for seed in seeds}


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


@pytest.mark.parametrize("gym_id", GYM_IDS)
def test_default_system_message_fits_the_gym(gym_id: str) -> None:
    """Every built-in gym briefs an agent in its own words: the role and the judgement, not a list of tools (D-67)."""
    package = PACKAGES[gym_id]
    text = package.system_message
    assert 100 <= len(text.split()) <= 300
    assert text.startswith("You "), "it addresses the agent"
    named = [tool for tool in package.registry.names() if re.search(rf"\b{re.escape(tool)}\b", text)]
    assert named == [], "tools are described to the model separately"
    others = [PACKAGES[other].system_message for other in GYM_IDS if other != gym_id]
    assert text.splitlines()[0] not in "\n".join(others), "each gym has its own text"


def test_rewording_the_system_message_does_not_change_the_package(tmp_path) -> None:
    root = tmp_path / "helpdesk"
    shutil.copytree(PACKAGES["helpdesk"].root, root, ignore=shutil.ignore_patterns("__pycache__"))
    before = compute_package_hash(root)
    (root / "environment" / "system_message.md").write_text("You are somebody else.", encoding="utf-8")
    assert compute_package_hash(root) == before
    assert GymPackage.load(root).system_message == "You are somebody else."
    (root / "environment" / "INSTRUCTIONS.md").write_text("Other rules.", encoding="utf-8")
    assert compute_package_hash(root) != before, "the instructions do reach the agent"
