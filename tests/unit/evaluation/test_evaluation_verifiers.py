"""The evaluation engine: every verifier type, scoring, success criteria and reward shaping.

Each test replays a short list of tool calls on a fresh Helpdesk instance through the real agent loop and
looks at the evaluation report — the same path a model's run takes.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from rlgym_agent import run_script
from rlgym_core import RunOutcome, TaskDefinition
from rlgym_core.evaluation import EvaluationReport

TASK_FILE = Path(__file__).resolve().parents[3] / "packages" / "gyms" / "helpdesk" / "tests" / "oracle_tasks" / "easy_raise_priority.json"

RAISE = {"tool_name": "set_ticket_priority", "arguments": {"ticket_id": "T-1107", "priority": "urgent"}}
READ = {"tool_name": "get_ticket", "arguments": {"ticket_id": "T-1107"}}
#: A real change to a ticket the task is not about (T-1066 starts with priority "low").
OTHER_TICKET = {"tool_name": "set_ticket_priority", "arguments": {"ticket_id": "T-1066", "priority": "urgent"}}
BAD_ARGUMENTS = {"tool_name": "set_ticket_priority", "arguments": {"ticket_id": "T-1107", "priority": "critical"}}

IS_URGENT = {"id": "is_urgent", "type": "sql", "query": "SELECT priority FROM tickets WHERE id = 'T-1107'", "expect": {"values": {"priority": "urgent"}}}
ALLOWED = [
    {"table": "tickets", "ops": ["update"], "pk": ["T-1107"], "columns": ["priority", "sla_due_at", "updated_at"]},
    {"table": "ticket_events", "ops": ["insert"], "where": {"ticket_id": {"in": ["T-1107"]}}},
]


def task(verifiers: list[dict[str, Any]], **overrides: Any) -> TaskDefinition:
    data = json.loads(TASK_FILE.read_text(encoding="utf-8"))
    data.update(verifiers=verifiers, **overrides)
    return TaskDefinition.model_validate(data)


async def evaluate(manager, verifiers: list[dict[str, Any]], script: list[dict[str, Any]], **overrides: Any):
    raw = await run_script(task(verifiers, **overrides), manager, script)
    assert raw.evaluation is not None
    report = raw.evaluation if isinstance(raw.evaluation, EvaluationReport) else EvaluationReport.model_validate(raw.evaluation)
    outcome = raw.outcome if isinstance(raw.outcome, RunOutcome) else RunOutcome.model_validate(raw.outcome)
    run = SimpleNamespace(evaluation=report, outcome=outcome, tool_results=raw.tool_results, steps=raw.steps)
    return run, {result.id: result for result in report.verifier_results}


# ------------------------------------------------------------------------------------------------- sql
async def test_sql_verifier_checks_the_final_state(manager):
    run, results = await evaluate(manager, [IS_URGENT], [RAISE])
    assert results["is_urgent"].passed and run.evaluation.success and run.evaluation.terminal_reward == 1.0

    run, results = await evaluate(manager, [IS_URGENT], [READ])
    failed = results["is_urgent"]
    assert not failed.passed and not run.evaluation.success and run.evaluation.terminal_reward == 0.0
    # Expected and actual values are reported, so a failure can be understood without re-running anything.
    assert "urgent" in json.dumps(failed.expected) and "normal" in json.dumps(failed.actual) and failed.explanation


async def test_sql_verifier_row_count_matchers_initial_state_and_episode_parameters(manager):
    verifiers = [
        {"id": "one_event", "type": "sql", "query": "SELECT id FROM ticket_events WHERE ticket_id = 'T-1107' AND event_type = 'priority_changed' AND created_at >= :episode_start", "expect": {"row_count": 1}},
        {"id": "at_least_one", "type": "sql", "query": "SELECT id FROM ticket_events WHERE ticket_id = 'T-1107'", "expect": {"row_count": {"gte": 1}}},
        {"id": "was_normal_before", "type": "sql", "database": "initial", "query": "SELECT priority FROM tickets WHERE id = 'T-1107'", "expect": {"values": {"priority": "normal"}}},
        {"id": "every_row_matches", "type": "sql", "query": "SELECT new_value FROM ticket_events WHERE ticket_id = 'T-1107' AND created_at >= :episode_start", "expect": {"values": {"new_value": {"in": ["urgent"]}}, "rows": "all"}},
    ]
    run, results = await evaluate(manager, verifiers, [RAISE])
    assert all(result.passed for result in results.values()), {name: result.explanation for name, result in results.items()}

    _, results = await evaluate(manager, verifiers, [READ])
    assert not results["one_event"].passed and results["was_normal_before"].passed


async def test_a_verifier_that_tries_to_write_is_an_error_and_never_a_pass(manager):
    destructive = {"id": "sneaky", "type": "sql", "query": "DELETE FROM tickets", "expect": {"row_count": 0}}
    run, results = await evaluate(manager, [destructive, IS_URGENT], [RAISE])
    assert not results["sneaky"].passed and results["sneaky"].error
    assert run.evaluation.has_verifier_errors and not run.evaluation.success
    # The database was not touched by the verifier: the other check still sees the ticket.
    assert results["is_urgent"].passed


# ------------------------------------------------------------------------------------------ state diff
async def test_state_diff_expected_changes(manager):
    verifier = {
        "id": "priority_raised",
        "type": "state_diff",
        "expected_changes": [{"table": "tickets", "op": "update", "pk": "T-1107", "fields": {"priority": {"from": "normal", "to": "urgent"}}}],
        "allowed_changes": ALLOWED,
    }
    _, results = await evaluate(manager, [verifier], [RAISE])
    assert results["priority_raised"].passed
    _, results = await evaluate(manager, [verifier], [READ])
    assert not results["priority_raised"].passed


async def test_changes_outside_the_allowed_set_are_collateral_damage(manager):
    verifiers = [IS_URGENT, {"id": "no_collateral_damage", "type": "state_diff", "allowed_changes": ALLOWED}]
    run, results = await evaluate(manager, verifiers, [RAISE])
    assert results["no_collateral_damage"].passed and run.evaluation.collateral_damage == []

    # The requested change was made, but another ticket was changed as well: the task fails.
    run, results = await evaluate(manager, verifiers, [RAISE, OTHER_TICKET])
    assert results["is_urgent"].passed and not results["no_collateral_damage"].passed
    assert not run.evaluation.success
    assert any(change.table == "tickets" and str(change.pk) == "T-1066" for change in run.evaluation.collateral_damage)


async def test_state_diff_without_an_allowed_list_does_not_check_collateral_damage(manager):
    verifier = {"id": "changed", "type": "state_diff", "expected_changes": [{"table": "tickets", "op": "update", "pk": "T-1107"}], "allowed_changes": None}
    run, results = await evaluate(manager, [verifier], [RAISE, OTHER_TICKET])
    assert results["changed"].passed and run.evaluation.collateral_damage == []


# ----------------------------------------------------------------------------------------- tool output
async def test_tool_output_verifier(manager):
    verifiers = [
        {"id": "called", "type": "tool_output", "tool_name": "set_ticket_priority", "called": True},
        {"id": "never_closed", "type": "tool_output", "tool_name": "update_ticket_status", "called": False},
        {"id": "exactly_once", "type": "tool_output", "tool_name": "set_ticket_priority", "count": 1},
        {"id": "with_arguments", "type": "tool_output", "tool_name": "set_ticket_priority", "arguments_match": {"ticket_id": "T-1107", "priority": {"in": ["high", "urgent"]}}},
        {"id": "with_result", "type": "tool_output", "tool_name": "set_ticket_priority", "result_match": {"ok": True, "data.previous_priority": "normal"}},
    ]
    _, results = await evaluate(manager, verifiers, [READ, RAISE])
    assert all(result.passed for result in results.values()), {name: result.explanation for name, result in results.items()}

    _, results = await evaluate(manager, verifiers, [READ])
    assert [name for name, result in results.items() if result.passed] == ["never_closed"]


async def test_failed_calls_do_not_count_as_calls(manager):
    called = {"id": "called", "type": "tool_output", "tool_name": "set_ticket_priority", "called": True}
    attempted = {**called, "id": "attempted", "only_successful": False}
    _, results = await evaluate(manager, [called, attempted], [BAD_ARGUMENTS])
    assert not results["called"].passed and results["attempted"].passed


# ------------------------------------------------------------------------------------------- composite
async def test_composite_verifiers(manager):
    # Verifier ids are unique across a task, nested ones included.
    def yes(tag: str) -> dict:
        return {"id": f"yes_{tag}", "type": "sql", "query": "SELECT 1 AS one", "expect": {"values": {"one": 1}}}

    def no(tag: str) -> dict:
        return {"id": f"no_{tag}", "type": "sql", "query": "SELECT 1 AS one", "expect": {"values": {"one": 2}}}

    def urgent(tag: str) -> dict:
        return {**IS_URGENT, "id": f"urgent_{tag}"}

    verifiers = [
        {"id": "all", "type": "composite", "op": "all_of", "verifiers": [yes("a"), urgent("a")]},
        {"id": "all_fails", "type": "composite", "op": "all_of", "verifiers": [yes("b"), no("b")]},
        {"id": "any", "type": "composite", "op": "any_of", "verifiers": [no("c"), yes("c")]},
        {"id": "two_of_three", "type": "composite", "op": "n_of", "n": 2, "verifiers": [yes("d"), no("d"), urgent("d")]},
        {"id": "three_of_three", "type": "composite", "op": "n_of", "n": 3, "verifiers": [yes("e"), no("e"), urgent("e")]},
        {"id": "negated", "type": "composite", "op": "not", "verifiers": [no("f")]},
    ]
    _, results = await evaluate(manager, verifiers, [RAISE])
    assert {name: result.passed for name, result in results.items()} == {"all": True, "all_fails": False, "any": True, "two_of_three": True, "three_of_three": False, "negated": True}
    assert [child.id for child in results["all_fails"].children] == ["yes_b", "no_b"]
    assert [child.passed for child in results["all_fails"].children] == [True, False]


# --------------------------------------------------------------------------------- scoring and success
async def test_score_is_the_weighted_share_of_passed_verifiers(manager):
    yes = {"id": "yes", "type": "sql", "query": "SELECT 1 AS one", "expect": {"values": {"one": 1}}, "weight": 3, "required": False}
    no = {"id": "no", "type": "sql", "query": "SELECT 1 AS one", "expect": {"values": {"one": 2}}, "weight": 1, "required": False}
    run, _ = await evaluate(manager, [yes, no], [READ])
    assert run.evaluation.score == 0.75 and run.evaluation.terminal_reward == 0.75
    # No *required* verifier failed, so under the default rule the task still counts as solved.
    assert run.evaluation.required_passed and run.evaluation.success


async def test_success_criteria_modes(manager):
    yes = {"id": "yes", "type": "sql", "query": "SELECT 1 AS one", "expect": {"values": {"one": 1}}, "weight": 3, "required": True}
    optional_no = {"id": "no", "type": "sql", "query": "SELECT 1 AS one", "expect": {"values": {"one": 2}}, "weight": 1, "required": False}
    required_no = {**optional_no, "required": True}

    async def success(verifiers, criteria) -> bool:
        run, _ = await evaluate(manager, verifiers, [READ], success_criteria=criteria)
        return run.evaluation.success

    assert await success([yes, optional_no], {"mode": "all_required"}) is True
    assert await success([yes, required_no], {"mode": "all_required"}) is False
    assert await success([yes, required_no], {"mode": "score_threshold", "threshold": 0.7}) is True  # 0.75 ≥ 0.7
    assert await success([yes, required_no], {"mode": "score_threshold", "threshold": 0.8}) is False
    assert await success([yes, optional_no], {"mode": "both", "threshold": 0.8}) is False  # required pass, score too low
    assert await success([yes, optional_no], {"mode": "both", "threshold": 0.7}) is True


async def test_python_verifiers_need_the_sandbox(manager):
    python = {"id": "custom", "type": "python", "code": "def verify(initial_db, final_db, trajectory, task):\n    return True\n"}
    run, results = await evaluate(manager, [IS_URGENT, python], [RAISE])
    # No sandbox runner was supplied: the verifier is reported as an error. It is never executed in-process
    # and never assumed to pass.
    assert not results["custom"].passed and "sandbox" in (results["custom"].error or "").lower()
    assert run.evaluation.has_verifier_errors and not run.evaluation.success


async def test_llm_judge_never_decides_success(manager):
    judge = {"id": "tone", "type": "llm_judge", "rubric": "The final answer is polite."}
    run, results = await evaluate(manager, [IS_URGENT, judge], [RAISE])
    assert results["is_urgent"].passed and run.evaluation.success and run.evaluation.terminal_reward == 1.0
    assert results["tone"].deterministic is False and results["tone"].required is False


# ------------------------------------------------------------------------------------- reward shaping
async def test_reward_shaping_changes_the_shaped_reward_only(manager):
    shaping = {"shaping": {"enabled": True, "invalid_args": -0.1, "tool_error": -0.05, "forbidden_action": -0.2, "collateral_damage": -0.3}}
    run, _ = await evaluate(manager, [IS_URGENT], [BAD_ARGUMENTS, RAISE], reward=shaping)
    assert run.evaluation.terminal_reward == 1.0 and run.evaluation.success
    assert run.evaluation.shaping_total < 0 and run.evaluation.shaped_reward == round(1.0 + run.evaluation.shaping_total, 10)
    assert run.evaluation.per_step_shaping[0] < 0 and run.evaluation.per_step_shaping[1] == 0

    off, _ = await evaluate(manager, [IS_URGENT], [BAD_ARGUMENTS, RAISE])
    assert off.evaluation.shaping_total == 0 and off.evaluation.shaped_reward == 1.0


# -------------------------------------------------------------------------------------------- limits
async def test_limits_truncate_the_episode_and_it_is_still_evaluated(manager):
    limits = {"max_steps": 12, "max_tool_calls": 1, "max_seconds": 300, "max_tokens": 150000}
    run, results = await evaluate(manager, [IS_URGENT], [READ, RAISE], limits=limits)
    assert run.outcome.termination_reason == "max_tool_calls" and run.outcome.tool_calls == 1
    assert run.outcome.evaluated and not results["is_urgent"].passed and run.outcome.success is False

    limits = {"max_steps": 1, "max_tool_calls": 15, "max_seconds": 300, "max_tokens": 150000}
    run, _ = await evaluate(manager, [IS_URGENT], [READ, RAISE], limits=limits)
    assert run.outcome.termination_reason == "max_steps" and run.outcome.steps == 1


async def test_write_tools_are_refused_when_the_task_disables_writes(manager):
    run, results = await evaluate(manager, [IS_URGENT], [RAISE], tool_policy={"allow_writes": False})
    refused = run.tool_results[0].result
    assert refused["ok"] is False and refused["error"]["code"] in ("WRITE_DISABLED", "PERMISSION_DENIED", "NOT_FOUND")
    assert not results["is_urgent"].passed and run.outcome.state_diff_summary.total_changes == 0


async def test_evaluation_is_deterministic(manager):
    verifiers = [IS_URGENT, {"id": "no_collateral_damage", "type": "state_diff", "allowed_changes": ALLOWED}]
    first, _ = await evaluate(manager, verifiers, [READ, RAISE])
    second, _ = await evaluate(manager, verifiers, [READ, RAISE])
    assert first.outcome.final_state_hash == second.outcome.final_state_hash
    assert first.outcome.initial_state_hash == second.outcome.initial_state_hash != first.outcome.final_state_hash
    strip = lambda report: [(r.id, r.passed, r.score, r.expected, r.actual) for r in report.verifier_results]  # noqa: E731
    assert strip(first.evaluation) == strip(second.evaluation)
