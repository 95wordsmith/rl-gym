"""Task definition contract and its validators."""

from __future__ import annotations

import copy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from core_samples import SQL_VERIFIER, STATE_DIFF_VERIFIER, TASK, oracle_task_files, read_json
from pydantic import ValidationError
from rlgym_core import (
    EpisodeSettings,
    InitialStateRef,
    Limits,
    OracleAction,
    RetryPolicy,
    SamplingOverrides,
    ShapingConfig,
    StateDiffVerifier,
    SuccessCriteria,
    TaskDefinition,
    ToolPolicy,
    default_collateral_verifier,
)


def _sql(verifier_id: str, **overrides: Any) -> dict[str, Any]:
    return {"id": verifier_id, "type": "sql", "query": "SELECT 1 AS n", "expect": {"values": {"n": 1}}, **overrides}


def _task(**overrides: Any) -> dict[str, Any]:
    return {"name": "T", "gym": {"id": "faulty"}, "user_prompt": "Do it.", **overrides}


# --------------------------------------------------------------------------- real tasks
@pytest.mark.parametrize("path", oracle_task_files(), ids=lambda p: f"{p.parents[2].name}/{p.stem}")
def test_real_oracle_tasks_are_valid(path: Path) -> None:
    data = read_json(path)
    task = TaskDefinition.model_validate(data)
    assert task.gym.id == path.parents[2].name
    assert task.oracle_solution, "every shipped oracle task carries its solution"
    assert task.collateral_verifiers(), "every shipped oracle task has an active collateral-damage check"
    assert task.difficulty == path.stem.split("_", 1)[0]
    assert TaskDefinition.model_validate(task.model_dump(mode="json")) == task


def test_minimal_task_defaults() -> None:
    task = TaskDefinition.model_validate(_task())
    assert task.id is None
    assert (task.category, task.difficulty, task.validation_status) == ("general", "medium", "draft")
    assert task.initial_state == InitialStateRef(type="gym_default")
    assert task.episode == EpisodeSettings(seed=0, initial_time=None)
    assert task.limits == Limits(max_steps=30, max_tool_calls=40, max_seconds=300, max_tokens=100_000)
    assert task.tool_policy == ToolPolicy(allow_writes=True, allowed_tools=None, denied_tools=[], write_block_mode="block")
    assert task.retry_policy == RetryPolicy(model_retries=3, backoff="exponential", base_delay_seconds=1.0, max_delay_seconds=30.0)
    assert task.stop_on_completion is True
    assert task.reward.shaping.enabled is False
    assert task.success_criteria == SuccessCriteria(mode="all_required", threshold=None)
    assert task.verifiers == [] and task.oracle_solution is None
    assert task.collateral_check_waived is False
    assert task.acting_principal_override is None


@pytest.mark.parametrize("missing", ["name", "gym", "user_prompt"])
def test_required_task_fields(missing: str) -> None:
    payload = _task()
    del payload[missing]
    with pytest.raises(ValidationError) as caught:
        TaskDefinition.model_validate(payload)
    assert caught.value.errors()[0]["loc"] == (missing,)


@pytest.mark.parametrize("overrides", [{"name": ""}, {"name": "x" * 201}, {"user_prompt": ""}, {"difficulty": "extreme"}, {"validation_status": "approved"}])
def test_invalid_scalar_fields(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        TaskDefinition.model_validate(_task(**overrides))


def test_unknown_task_field_is_rejected() -> None:
    with pytest.raises(ValidationError) as caught:
        TaskDefinition.model_validate(_task(sucess_criteria={"mode": "all_required"}))
    assert caught.value.errors()[0]["type"] == "extra_forbidden"


# --------------------------------------------------------------------------- verifier ids
def test_duplicate_top_level_verifier_ids() -> None:
    with pytest.raises(ValidationError, match="duplicate verifier id 'same'"):
        TaskDefinition.model_validate(_task(verifiers=[_sql("same"), _sql("other"), _sql("same")]))


def test_duplicate_id_between_composite_and_its_child() -> None:
    composite = {"id": "same", "type": "composite", "op": "all_of", "verifiers": [_sql("same")]}
    with pytest.raises(ValidationError, match="duplicate verifier id 'same'"):
        TaskDefinition.model_validate(_task(verifiers=[composite]))


def test_duplicate_id_between_top_level_and_nested_verifier() -> None:
    composite = {"id": "group", "type": "composite", "any_of": [_sql("a"), _sql("b")]}
    with pytest.raises(ValidationError, match="duplicate verifier id 'b'"):
        TaskDefinition.model_validate(_task(verifiers=[composite, _sql("b")]))


def test_duplicate_id_inside_deeply_nested_composites() -> None:
    inner = {"id": "inner", "type": "composite", "not": _sql("leaf")}
    outer = {"id": "outer", "type": "composite", "all_of": [inner, {"id": "inner2", "type": "composite", "not": _sql("leaf")}]}
    with pytest.raises(ValidationError, match="duplicate verifier id 'leaf'"):
        TaskDefinition.model_validate(_task(verifiers=[outer]))


def test_unique_ids_across_nesting_levels_are_fine() -> None:
    outer = {"id": "outer", "type": "composite", "all_of": [_sql("a"), {"id": "inner", "type": "composite", "not": _sql("b")}]}
    task = TaskDefinition.model_validate(_task(verifiers=[outer, _sql("c")]))
    assert [v.id for v in task.verifiers] == ["outer", "c"]


# --------------------------------------------------------------------------- initial state
@pytest.mark.parametrize(
    ("state_type", "field"),
    [("snapshot", "snapshot_id"), ("uploaded_database", "database_id"), ("previous_run_final_state", "run_id")],
)
def test_initial_state_requires_its_reference(state_type: str, field: str) -> None:
    with pytest.raises(ValidationError, match=f"requires '{field}'"):
        InitialStateRef.model_validate({"type": state_type})
    with pytest.raises(ValidationError, match=f"requires '{field}'"):
        InitialStateRef.model_validate({"type": state_type, field: ""})
    wrong_field = next(name for name in ("snapshot_id", "database_id", "run_id") if name != field)
    with pytest.raises(ValidationError):
        InitialStateRef.model_validate({"type": state_type, wrong_field: "x"})
    assert getattr(InitialStateRef.model_validate({"type": state_type, field: "ref-1"}), field) == "ref-1"


def test_gym_default_initial_state_needs_nothing() -> None:
    assert InitialStateRef().type == "gym_default"
    assert InitialStateRef.model_validate({"type": "gym_default"}).snapshot_id is None


def test_unknown_initial_state_type() -> None:
    with pytest.raises(ValidationError):
        InitialStateRef.model_validate({"type": "from_thin_air"})


def test_initial_state_error_is_located_inside_the_task() -> None:
    with pytest.raises(ValidationError) as caught:
        TaskDefinition.model_validate(_task(initial_state={"type": "snapshot"}))
    assert caught.value.errors()[0]["loc"] == ("initial_state",)


# --------------------------------------------------------------------------- success criteria
@pytest.mark.parametrize("mode", ["score_threshold", "both"])
def test_threshold_modes_require_a_threshold(mode: str) -> None:
    with pytest.raises(ValidationError, match="requires a threshold"):
        SuccessCriteria.model_validate({"mode": mode})
    assert SuccessCriteria.model_validate({"mode": mode, "threshold": 0.0}).threshold == 0.0
    assert SuccessCriteria.model_validate({"mode": mode, "threshold": 1}).threshold == 1.0


def test_all_required_needs_no_threshold() -> None:
    assert SuccessCriteria().mode == "all_required"
    assert SuccessCriteria(mode="all_required", threshold=0.5).threshold == 0.5


@pytest.mark.parametrize("threshold", [-0.01, 1.01, 2, "high"])
def test_threshold_must_be_a_fraction(threshold: Any) -> None:
    with pytest.raises(ValidationError):
        SuccessCriteria.model_validate({"mode": "score_threshold", "threshold": threshold})


def test_unknown_success_mode() -> None:
    with pytest.raises(ValidationError):
        SuccessCriteria.model_validate({"mode": "majority"})


# --------------------------------------------------------------------------- limits and policies
@pytest.mark.parametrize(
    "limits",
    [
        {"max_steps": 0},
        {"max_steps": 1001},
        {"max_tool_calls": -1},
        {"max_tool_calls": 5001},
        {"max_seconds": 0},
        {"max_seconds": 86401},
        {"max_tokens": 0},
        {"max_steps": 2.5},
    ],
)
def test_limits_out_of_range(limits: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Limits.model_validate(limits)


@pytest.mark.parametrize(
    "limits",
    [{"max_steps": 1}, {"max_steps": 1000}, {"max_tool_calls": 0}, {"max_tool_calls": 5000}, {"max_seconds": 0.001}, {"max_seconds": 86400}, {"max_tokens": 1}],
)
def test_limits_at_the_boundaries(limits: dict[str, Any]) -> None:
    assert Limits.model_validate(limits).model_dump(exclude_unset=True) == limits


@pytest.mark.parametrize(
    "policy",
    [{"model_retries": -1}, {"model_retries": 21}, {"backoff": "linear"}, {"base_delay_seconds": -0.1}, {"max_delay_seconds": -1}],
)
def test_retry_policy_out_of_range(policy: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        RetryPolicy.model_validate(policy)


@pytest.mark.parametrize("backoff", ["exponential", "fixed", "none"])
def test_retry_backoff_modes(backoff: str) -> None:
    assert RetryPolicy(backoff=backoff, model_retries=0).backoff == backoff


@pytest.mark.parametrize("field", ["invalid_args", "tool_error", "forbidden_action", "collateral_damage"])
def test_shaping_values_are_penalties(field: str) -> None:
    assert getattr(ShapingConfig.model_validate({field: 0}), field) == 0
    assert getattr(ShapingConfig.model_validate({field: -3.5}), field) == -3.5
    with pytest.raises(ValidationError):
        ShapingConfig.model_validate({field: 0.01})


def test_shaping_defaults() -> None:
    shaping = ShapingConfig()
    assert shaping.enabled is False
    assert (shaping.invalid_args, shaping.tool_error, shaping.forbidden_action, shaping.collateral_damage) == (-0.02, -0.01, -0.1, -0.2)


@pytest.mark.parametrize("sampling", [{"temperature": -0.1}, {"temperature": 2.1}, {"max_output_tokens": 0}])
def test_sampling_overrides_out_of_range(sampling: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        SamplingOverrides.model_validate(sampling)


def test_tool_policy_block_modes() -> None:
    assert ToolPolicy().write_block_mode == "block"
    assert ToolPolicy(write_block_mode="hide").write_block_mode == "hide"
    with pytest.raises(ValidationError):
        ToolPolicy.model_validate({"write_block_mode": "ignore"})
    assert ToolPolicy(allowed_tools=[]).allowed_tools == []  # "no tool at all" is different from null = "all tools"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2026-05-01T10:00:00Z", datetime(2026, 5, 1, 10, 0, tzinfo=UTC)),
        ("2026-05-01T10:00:00", datetime(2026, 5, 1, 10, 0, tzinfo=UTC)),
        ("2026-05-01T10:00:00-05:00", datetime(2026, 5, 1, 15, 0, tzinfo=UTC)),
    ],
)
def test_episode_initial_time_is_normalised_to_utc(value: str, expected: datetime) -> None:
    settings = EpisodeSettings.model_validate({"seed": 4, "initial_time": value})
    assert settings.initial_time == expected
    assert settings.initial_time is not None and settings.initial_time.utcoffset() == timedelta(0)
    assert settings.seed == 4


def test_oracle_action_contract() -> None:
    action = OracleAction.model_validate({"tool_name": "get_note"})
    assert action.arguments == {}
    with pytest.raises(ValidationError):
        OracleAction.model_validate({"tool": "get_note"})
    with pytest.raises(ValidationError):
        OracleAction.model_validate({"tool_name": "get_note", "arguments": ["positional"]})


def test_empty_oracle_solution_is_distinct_from_a_missing_one() -> None:
    assert TaskDefinition.model_validate(_task(oracle_solution=[])).oracle_solution == []
    assert TaskDefinition.model_validate(_task()).oracle_solution is None


# --------------------------------------------------------------------------- collateral verifiers
def test_collateral_verifiers_are_state_diffs_with_an_allowed_set() -> None:
    expected_only = {"id": "expected_only", "type": "state_diff", "expected_changes": [{"table": "notes", "op": "insert"}]}
    empty_allowed = {"id": "nothing_may_change", "type": "state_diff", "allowed_changes": []}
    task = TaskDefinition.model_validate(_task(verifiers=[_sql("a"), expected_only, empty_allowed, STATE_DIFF_VERIFIER]))
    assert [v.id for v in task.collateral_verifiers()] == ["nothing_may_change", "v_diff"]


def test_collateral_verifiers_are_found_inside_composites() -> None:
    nested = {"id": "group", "type": "composite", "all_of": [_sql("a"), {"id": "deep", "type": "composite", "not": STATE_DIFF_VERIFIER}]}
    task = TaskDefinition.model_validate(_task(verifiers=[nested]))
    assert [v.id for v in task.collateral_verifiers()] == ["v_diff"]


def test_task_without_collateral_verifier() -> None:
    assert TaskDefinition.model_validate(_task(verifiers=[_sql("a")])).collateral_verifiers() == []


def test_default_collateral_verifier_allows_nothing() -> None:
    verifier = default_collateral_verifier()
    assert isinstance(verifier, StateDiffVerifier)
    assert verifier.id == "no_collateral_damage"
    assert verifier.allowed_changes == [] and verifier.is_collateral_check
    assert verifier.required and verifier.weight == 1.0
    assert verifier.failure_message
    task = TaskDefinition.model_validate(_task(verifiers=[verifier.model_dump()]))
    assert task.collateral_verifiers() == [verifier]
    assert default_collateral_verifier() is not verifier  # a fresh object every time


# --------------------------------------------------------------------------- definition hash
def test_definition_hash_is_stable() -> None:
    one = TaskDefinition.model_validate(copy.deepcopy(TASK))
    two = TaskDefinition.model_validate(copy.deepcopy(TASK))
    assert one.definition_hash() == two.definition_hash()
    assert len(one.definition_hash()) == 64
    assert TaskDefinition.model_validate(one.model_dump(mode="json")).definition_hash() == one.definition_hash()


def test_definition_hash_ignores_key_order_and_explicit_defaults() -> None:
    base = _task(verifiers=[_sql("a")])
    reordered = dict(reversed(list(base.items())))
    spelled_out = {**base, "stop_on_completion": True, "limits": {"max_steps": 30}, "category": "general"}
    reference = TaskDefinition.model_validate(base).definition_hash()
    assert TaskDefinition.model_validate(reordered).definition_hash() == reference
    assert TaskDefinition.model_validate(spelled_out).definition_hash() == reference


@pytest.mark.parametrize(
    "overrides",
    [{"id": "another-id"}, {"name": "Renamed"}, {"description": "Reworded."}, {"tags": ["x"]}, {"validation_status": "invalid"}],
    ids=lambda o: next(iter(o)),
)
def test_definition_hash_ignores_cosmetic_fields(overrides: dict[str, Any]) -> None:
    base = TaskDefinition.model_validate(copy.deepcopy(TASK))
    changed = TaskDefinition.model_validate({**copy.deepcopy(TASK), **overrides})
    assert changed.definition_hash() == base.definition_hash()


@pytest.mark.parametrize(
    "overrides",
    [
        {"user_prompt": "Archive the other agenda."},
        {"system_message": "Be bold."},
        {"gym": {"id": "faulty", "version": "0.2.0"}},
        {"gym": {"id": "helpdesk", "version": "0.1.0"}},
        {"difficulty": "easy"},
        {"category": "other"},
        {"benchmark": None},
        {"initial_state": {"type": "gym_default"}},
        {"acting_principal_override": None},
        {"episode": {"seed": 12, "initial_time": "2026-01-02T03:04:05Z"}},
        {"limits": {"max_steps": 8, "max_tool_calls": 9, "max_seconds": 60.5, "max_tokens": 1234}},
        {"tool_policy": {"allow_writes": True}},
        {"retry_policy": {"model_retries": 0}},
        {"stop_on_completion": True},
        {"reward": {"shaping": {"enabled": False}}},
        {"sampling": {"temperature": 0.4}},
        {"verifiers": [SQL_VERIFIER]},
        {"verifiers": [{**SQL_VERIFIER, "weight": 3.0}, STATE_DIFF_VERIFIER]},
        {"success_criteria": {"mode": "all_required"}},
        {"oracle_solution": []},
        {"oracle_solution": None},
        {"collateral_check_waived": False},
    ],
    ids=lambda o: next(iter(o)),
)
def test_definition_hash_changes_with_anything_that_affects_validation(overrides: dict[str, Any]) -> None:
    base = TaskDefinition.model_validate(copy.deepcopy(TASK))
    changed = TaskDefinition.model_validate({**copy.deepcopy(TASK), **overrides})
    assert changed != base
    assert changed.definition_hash() != base.definition_hash()


def test_definition_hash_of_a_real_task_survives_a_file_round_trip(task_data: dict[str, Any]) -> None:
    task = TaskDefinition.model_validate(task_data)
    reloaded = TaskDefinition.model_validate_json(task.model_dump_json())
    assert reloaded.definition_hash() == task.definition_hash()
    task_data["verifiers"][0]["expect"]["values"]["n"] = 2
    assert TaskDefinition.model_validate(task_data).definition_hash() != task.definition_hash()
