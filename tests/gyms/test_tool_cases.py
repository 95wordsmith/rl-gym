"""Every data-driven tool case of every built-in gym (success, invalid input, permissions, state machine)."""

from __future__ import annotations

import pytest
from rlgym_core import InitialStateRef
from rlgym_envruntime.testing import coverage_problems, run_tool_case, run_tool_suite

from ._params import GYM_IDS, PACKAGES, extra_seed_params, tool_case_params


@pytest.mark.parametrize(("gym_id", "case_id"), tool_case_params(), ids=lambda value: str(value))
def test_tool_case(gym_id: str, case_id: str, session_manager) -> None:
    package = PACKAGES[gym_id]
    case = next(c for c in package.tool_cases() if c.get("id") == case_id)
    env = session_manager.create(gym_id, kind="test")
    try:
        result = run_tool_case(env, case)
    finally:
        env.close()
        session_manager.delete(env.instance_id)
    assert result.passed, "\n".join(result.problems)
    # On its own default database a built-in gym has the data every one of its cases looks up.
    assert not result.skipped, f"skipped on the gym's default database: {result.reason}"


@pytest.mark.parametrize(("gym_id", "seed_id"), extra_seed_params(), ids=lambda value: str(value))
def test_tool_cases_pass_on_every_other_seed_database(gym_id: str, seed_id: str, session_manager) -> None:
    """A gym with several seed databases promises that its tools work on each of them."""
    package = PACKAGES[gym_id]
    report = run_tool_suite(
        package,
        lambda: session_manager.create(gym_id, kind="test"),
        seed_id=seed_id,
        initial_state=InitialStateRef(type="seed_database", seed_id=seed_id),
        cleanup=lambda env: session_manager.delete(env.instance_id),
    )
    failed = [str(result) for result in report.results if not result.passed]
    assert failed == []
    assert report.passed > 0 and report.seed_id == seed_id
    # A case may be skipped when what it looks up does not exist in this data - but not most of them.
    assert report.skipped <= len(report.results) // 4, f"{report.skipped} of {len(report.results)} cases were skipped"


@pytest.mark.parametrize("gym_id", GYM_IDS)
def test_tool_case_coverage(gym_id: str) -> None:
    """Each tool has success + invalid-input cases, plus permission / state-machine cases where applicable."""
    assert coverage_problems(PACKAGES[gym_id]) == []
