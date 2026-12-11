"""Oracle validation (spec §10) for every oracle task of every built-in gym, through the real agent loop."""

from __future__ import annotations

import pytest
from rlgym_agent import validate_task

from ._params import PACKAGES, oracle_task_params

WORKED_EXAMPLE_PROMPT = (
    "Create a high-priority support ticket for customer John Doe about the duplicate charge on his March invoice, "
    "and assign it to the Billing group."
)


@pytest.mark.parametrize(("gym_id", "task_id"), oracle_task_params(), ids=lambda value: str(value))
async def test_oracle_task_validates(gym_id: str, task_id: str, session_manager) -> None:
    task = next(t for t in PACKAGES[gym_id].oracle_tasks() if (t.id or t.name) == task_id)
    report = await validate_task(task, session_manager)
    failed = [f"{c.id} [{c.status}]: {c.detail}" for c in report.checks if c.blocking and c.status != "pass"]
    assert report.valid, "\n".join(failed)
    for check_id in ("solvable", "not_trivial", "deterministic", "collateral_check"):
        assert report.check(check_id).status == "pass", f"{check_id}: {report.check(check_id).detail}"
    # Built-in tasks must not leak looked-up values in their prompts.
    assert report.check("prompt_hygiene").status == "pass", report.check("prompt_hygiene").detail


def test_worked_example_exists_as_helpdesk_task() -> None:
    """Spec §9: the John Doe / John Dough example must be a real Helpdesk oracle task."""
    tasks = [t for t in PACKAGES["helpdesk"].oracle_tasks() if t.user_prompt == WORKED_EXAMPLE_PROMPT]
    assert len(tasks) == 1
    task = tasks[0]
    assert [a.tool_name for a in task.oracle_solution] == ["search_customers", "list_groups", "create_ticket"]
    assert task.collateral_verifiers(), "the worked example must carry a collateral-damage check"
