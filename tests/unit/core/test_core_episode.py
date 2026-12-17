"""Episode-interface contracts: actions, episode configuration, state/diff/report records."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError
from rlgym_core import (
    TERMINAL_RUN_STATUSES,
    TRUNCATION_REASONS,
    EpisodeConfig,
    EpisodeStatus,
    FinalAnswerAction,
    GymEnv,
    GymValidationReport,
    Limits,
    ModelConfig,
    ModelPricing,
    Observation,
    RowChange,
    RunStatus,
    SchemaInfo,
    ShapingConfig,
    StateDiff,
    StepType,
    TableChangeCounts,
    TableInfo,
    TerminationReason,
    ToolCallAction,
    ToolPolicy,
    ValidationCheck,
    ValidationReport,
    parse_action,
    summarize_changes,
)


# --------------------------------------------------------------------------- parse_action
def test_parse_action_tool_call_without_type() -> None:
    action = parse_action({"tool_name": "get_note", "arguments": {"note_id": "N-001"}})
    assert isinstance(action, ToolCallAction)
    assert (action.type, action.tool_name, action.arguments) == ("tool_call", "get_note", {"note_id": "N-001"})
    assert action.call_id is None and action.argument_error is None


def test_parse_action_tool_call_with_every_field() -> None:
    action = parse_action({"type": "tool_call", "tool_name": "get_note", "arguments": {}, "call_id": "c1", "argument_error": "bad json"})
    assert isinstance(action, ToolCallAction)
    assert (action.call_id, action.argument_error) == ("c1", "bad json")


def test_parse_action_arguments_default_to_an_empty_object() -> None:
    action = parse_action({"tool_name": "list_notes"})
    assert isinstance(action, ToolCallAction) and action.arguments == {}


@pytest.mark.parametrize("payload", [{"type": "final_answer", "content": "All done."}, {"type": "final_answer"}])
def test_parse_action_final_answer(payload: dict[str, Any]) -> None:
    action = parse_action(payload)
    assert isinstance(action, FinalAnswerAction)
    assert action.content == payload.get("content", "")


@pytest.mark.parametrize("action", [ToolCallAction(tool_name="get_note"), FinalAnswerAction(type="final_answer", content="x")])
def test_parse_action_passes_instances_through(action: Any) -> None:
    assert parse_action(action) is action


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"arguments": {}},
        {"type": "tool_call"},
        {"type": "bogus", "tool_name": "x"},
        {"type": "final_answer", "tool_name": "get_note"},
        {"tool_name": "get_note", "content": "x"},
        {"tool_name": "get_note", "arguments": ["positional"]},
        {"tool_name": "get_note", "arguments": "{}"},
        {"tool_name": 5},
        {"tool_name": "get_note", "args": {}},
        {"type": "final_answer", "content": 5},
        "get_note",
        ["get_note", {}],
        None,
        42,
    ],
)
def test_parse_action_rejects_malformed_actions(payload: Any) -> None:
    with pytest.raises(ValidationError):
        parse_action(payload)


# --------------------------------------------------------------------------- episode config / status
def test_episode_config_defaults() -> None:
    config = EpisodeConfig()
    assert config.user_prompt is None and config.initial_time is None and config.acting_principal_override is None
    assert config.limits == Limits() and config.tool_policy == ToolPolicy() and config.shaping == ShapingConfig()
    assert (config.enable_submit_tool, config.validate_outputs) == (False, False)
    assert (config.step_diff, config.enforce_step_limit) == (True, True)


def test_episode_config_defaults_are_not_shared_between_instances() -> None:
    first, second = EpisodeConfig(), EpisodeConfig()
    first.tool_policy.denied_tools.append("crash")
    assert second.tool_policy.denied_tools == []


def test_episode_status_persists_and_restores() -> None:
    status = EpisodeStatus(seed=4, initial_time=datetime(2026, 3, 1, 12, tzinfo=UTC), config=EpisodeConfig(validate_outputs=True))
    assert (status.status, status.step_index, status.tool_calls) == ("active", 0, 0)
    restored = EpisodeStatus.model_validate_json(status.model_dump_json())
    assert restored == status
    assert restored.config.validate_outputs is True


@pytest.mark.parametrize("value", ["paused", "", "ACTIVE"])
def test_episode_status_value_is_closed(value: str) -> None:
    with pytest.raises(ValidationError):
        EpisodeStatus(initial_time=datetime(2026, 1, 1, tzinfo=UTC), status=value)


def test_episode_status_ignores_bookkeeping_keys_of_newer_versions() -> None:
    status = EpisodeStatus.model_validate({"initial_time": "2026-01-01T00:00:00Z", "written_by": "a newer runtime"})
    assert "written_by" not in status.model_dump()


@pytest.mark.parametrize("kind", ["initial", "tool_result", "final", "system"])
def test_observation_kinds(kind: str) -> None:
    assert Observation(kind=kind, text="t").kind == kind


def test_observation_kind_is_closed() -> None:
    with pytest.raises(ValidationError):
        Observation(kind="thought", text="t")


def test_gym_env_protocol_is_runtime_checkable() -> None:
    class Complete:
        def reset(self, *, seed: int, initial_state: Any, episode_config: Any) -> Any: ...

        def step(self, action: Any) -> Any: ...

        def state_snapshot(self) -> Any: ...

        def close(self) -> None: ...

    class Incomplete:
        def reset(self, *, seed: int, initial_state: Any, episode_config: Any) -> Any: ...

    assert isinstance(Complete(), GymEnv)
    assert not isinstance(Incomplete(), GymEnv)


# --------------------------------------------------------------------------- diff records
def _change(table: str, op: str, pk: Any = 1) -> RowChange:
    before = None if op == "insert" else {"id": pk, "v": "old"}
    after = None if op == "delete" else {"id": pk, "v": "new"}
    return RowChange(table=table, op=op, pk=pk, before=before, after=after, changed_columns=["v"] if op == "update" else [])


def test_table_change_counts_total() -> None:
    assert TableChangeCounts().total == 0
    assert TableChangeCounts(inserted=1, updated=2, deleted=3).total == 6


def test_summarize_changes_counts_per_table_and_sorts_tables() -> None:
    changes = [_change("notes", "insert"), _change("users", "delete"), _change("notes", "update", 2), _change("notes", "insert", 3), _change("log", "insert")]
    summary = summarize_changes(changes)
    assert list(summary.tables) == ["log", "notes", "users"]
    assert summary.tables["notes"] == TableChangeCounts(inserted=2, updated=1, deleted=0)
    assert summary.tables["users"] == TableChangeCounts(deleted=1)
    assert summary.total_changes == 5 == sum(counts.total for counts in summary.tables.values())


def test_summarize_no_changes() -> None:
    summary = summarize_changes([])
    assert summary.tables == {} and summary.total_changes == 0


def test_state_diff_from_changes_derives_the_summary() -> None:
    changes = [_change("notes", "update"), _change("notes", "delete", 2)]
    diff = StateDiff.from_changes(changes, initial_hash="a", final_hash="b", truncated=True)
    assert diff.changes == changes
    assert diff.summary == summarize_changes(changes)
    assert (diff.initial_hash, diff.final_hash, diff.truncated) == ("a", "b", True)


@pytest.mark.parametrize(("op", "expected"), [("insert", "new"), ("update", "new"), ("delete", "old")])
def test_row_change_row_is_the_row_matchers_apply_to(op: str, expected: str) -> None:
    assert _change("notes", op).row["v"] == expected


def test_row_change_row_is_never_none() -> None:
    assert RowChange(table="t", op="delete", pk=1).row == {}
    assert RowChange(table="t", op="insert", pk=1).row == {}


def test_row_change_operation_is_closed() -> None:
    with pytest.raises(ValidationError):
        RowChange(table="t", op="upsert", pk=1)


def test_schema_info_table_lookup() -> None:
    schema = SchemaInfo(tables=[TableInfo(name="notes", primary_key=["id"]), TableInfo(name="users")])
    assert schema.engine == "sqlite"
    found = schema.table("notes")
    assert found is not None and found.primary_key == ["id"]
    assert schema.table("missing") is None


# --------------------------------------------------------------------------- reports
def _check(check_id: str, status: str, *, blocking: bool = True) -> ValidationCheck:
    return ValidationCheck(id=check_id, label=f"Label of {check_id}", status=status, blocking=blocking, detail=f"detail of {check_id}")


def test_validation_report_check_lookup() -> None:
    report = ValidationReport(valid=True, checks=[_check("solvable", "pass"), _check("solvable", "fail"), _check("deterministic", "pass")])
    first = report.check("solvable")
    assert first is not None and first.status == "pass"  # the first match wins
    assert report.check("unknown") is None


@pytest.mark.parametrize("status", ["pass", "fail", "warn", "skip", "error"])
def test_validation_check_statuses(status: str) -> None:
    assert _check("x", status).status == status


def test_validation_check_status_is_closed() -> None:
    with pytest.raises(ValidationError):
        ValidationCheck(id="x", label="l", status="ok")


def test_gym_validation_report_problems_lists_blocking_failures_only() -> None:
    report = GymValidationReport(
        valid=False,
        checks=[
            _check("manifest", "pass"),
            _check("tool_schemas", "fail"),
            _check("database", "error"),
            _check("tool_case_coverage", "warn", blocking=False),
            _check("instructions", "fail", blocking=False),
            _check("oracle_tasks", "skip"),
        ],
    )
    assert report.problems() == ["Label of tool_schemas: detail of tool_schemas", "Label of database: detail of database"]
    found = report.check("tool_case_coverage")
    assert found is not None and found.blocking is False
    assert report.check("nope") is None


def test_gym_validation_report_defaults() -> None:
    report = GymValidationReport(valid=True)
    assert report.checks == [] and report.task_reports == {} and report.tool_case_results == [] and report.stats == {}
    assert report.problems() == []


# --------------------------------------------------------------------------- run vocabulary
def test_termination_reasons() -> None:
    assert {reason.value for reason in TerminationReason} == {
        "final_answer",
        "max_steps",
        "max_tool_calls",
        "timeout",
        "token_limit",
        "cancelled",
        "error",
        "stopped",
    }
    assert TRUNCATION_REASONS == {
        TerminationReason.max_steps,
        TerminationReason.max_tool_calls,
        TerminationReason.timeout,
        TerminationReason.token_limit,
    }
    assert TerminationReason.final_answer not in TRUNCATION_REASONS
    assert TerminationReason.stopped not in TRUNCATION_REASONS


def test_run_statuses() -> None:
    assert {status.value for status in RunStatus} == {"queued", "running", "paused", "succeeded", "failed", "error", "cancelled", "timed_out"}
    assert TERMINAL_RUN_STATUSES == set(RunStatus) - {RunStatus.queued, RunStatus.running, RunStatus.paused}


def test_step_types() -> None:
    # ``user_message`` occurs in chat sessions only: a run has one prompt, which its task holds.
    assert {step_type.value for step_type in StepType} == {"system_event", "user_message", "agent_message", "tool_call", "tool_result", "error"}


# --------------------------------------------------------------------------- model config
@pytest.mark.parametrize(
    ("tokens_in", "tokens_out", "expected"),
    [(0, 0, 0.0), (1_000_000, 0, 3.0), (0, 1_000_000, 15.0), (1000, 2000, 0.033), (123, 456, (123 * 3.0 + 456 * 15.0) / 1_000_000)],
)
def test_pricing_cost_is_per_million_tokens(tokens_in: int, tokens_out: int, expected: float) -> None:
    pricing = ModelPricing(input_per_million=3.0, output_per_million=15.0)
    assert pricing.cost(tokens_in, tokens_out) == pytest.approx(expected)


def test_default_pricing_is_free() -> None:
    assert ModelPricing().cost(10**9, 10**9) == 0.0


def test_model_config_helpers() -> None:
    scripted = ModelConfig(display_name="Oracle", provider="scripted", model_identifier="oracle")
    hosted = ModelConfig(display_name="Hosted", provider="openai", model_identifier="some-model", api_key="sk-secret-value")
    assert scripted.is_scripted and not hosted.is_scripted
    assert hosted.label == "openai/some-model"
    assert scripted.pricing == ModelPricing() and scripted.tool_mode == "auto" and scripted.timeout_seconds == 120.0


def test_model_config_never_shows_the_api_key_in_its_repr() -> None:
    hosted = ModelConfig(display_name="Hosted", provider="openai", model_identifier="some-model", api_key="sk-secret-value")
    assert "sk-secret-value" not in repr(hosted)
    assert "sk-secret-value" not in str(hosted)


@pytest.mark.parametrize("overrides", [{"provider": "skynet"}, {"tool_mode": "telepathy"}])
def test_model_config_vocabularies_are_closed(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ModelConfig.model_validate({"display_name": "M", "provider": "openai", "model_identifier": "m", **overrides})
