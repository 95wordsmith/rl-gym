"""Every data-driven tool case of every built-in gym (success, invalid input, permissions, state machine)."""

from __future__ import annotations

import pytest
from rlgym_envruntime.testing import coverage_problems, run_tool_case

from ._params import GYM_IDS, PACKAGES, tool_case_params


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


@pytest.mark.parametrize("gym_id", GYM_IDS)
def test_tool_case_coverage(gym_id: str) -> None:
    """Each tool has success + invalid-input cases, plus permission / state-machine cases where applicable."""
    assert coverage_problems(PACKAGES[gym_id]) == []
