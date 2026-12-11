"""Every contract round-trips, and author-facing contracts reject unknown fields."""

from __future__ import annotations

import json
from typing import Any

import pytest
import rlgym_core as core
from core_samples import SAMPLES, VERIFIERS_BY_TYPE, exported_models, extra_mode
from pydantic import BaseModel, TypeAdapter, ValidationError
from rlgym_core.common import Contract, Record

MODELS = exported_models()
UNKNOWN = "definitely_not_a_field"

#: Contracts a gym or task author writes by hand: a typo must be an error, not silently ignored.
AUTHOR_FACING = [
    core.GymManifest,
    core.RuntimeSpec,
    core.DatabaseSpec,
    core.EnvironmentSpec,
    core.ActingPrincipal,
    core.GymLimits,
    core.GymView,
    core.ToolDefinition,
    core.ToolExample,
    core.ToolsFile,
    core.TaskDefinition,
    core.GymRef,
    core.InitialStateRef,
    core.EpisodeSettings,
    core.Limits,
    core.ToolPolicy,
    core.RetryPolicy,
    core.ShapingConfig,
    core.RewardConfig,
    core.SuccessCriteria,
    core.SamplingOverrides,
    core.OracleAction,
    core.SqlVerifier,
    core.SqlExpect,
    core.PythonVerifier,
    core.ToolOutputVerifier,
    core.StateDiffVerifier,
    core.ExpectedChange,
    core.AllowedChange,
    core.CompositeVerifier,
    core.LlmJudgeVerifier,
    core.EpisodeConfig,
    core.ToolCallAction,
    core.FinalAnswerAction,
]


def _name(model: type[BaseModel]) -> str:
    return model.__name__


def test_every_exported_model_has_a_sample() -> None:
    missing = [model.__name__ for model in MODELS if model not in SAMPLES]
    assert not missing, f"add a sample payload to core_samples.SAMPLES for: {missing}"
    assert len(MODELS) >= 70


@pytest.mark.parametrize("model", MODELS, ids=_name)
def test_sample_sets_non_default_values(model: type[BaseModel]) -> None:
    """Guards the round-trip tests below against vacuous samples."""
    instance = model.model_validate(SAMPLES[model])
    explicitly_set = instance.model_fields_set
    assert explicitly_set, "the sample sets no field at all"
    required = {name for name, field in model.model_fields.items() if field.is_required()}
    assert required <= explicitly_set


@pytest.mark.parametrize("model", MODELS, ids=_name)
def test_python_round_trip(model: type[BaseModel]) -> None:
    instance = model.model_validate(SAMPLES[model])
    assert model.model_validate(instance.model_dump()) == instance
    assert model.model_validate(instance.model_dump(by_alias=True)) == instance


@pytest.mark.parametrize("model", MODELS, ids=_name)
def test_json_round_trip(model: type[BaseModel]) -> None:
    instance = model.model_validate(SAMPLES[model])
    as_json = instance.model_dump_json()
    assert model.model_validate_json(as_json) == instance
    assert model.model_validate(json.loads(as_json)) == instance
    assert model.model_validate(instance.model_dump(mode="json", by_alias=True)) == instance


@pytest.mark.parametrize("model", MODELS, ids=_name)
def test_dump_is_stable(model: type[BaseModel]) -> None:
    """dump ∘ validate ∘ dump is the identity on the dumped form (no drift on repeated round trips)."""
    first = model.model_validate(SAMPLES[model]).model_dump(mode="json")
    second = model.model_validate(first).model_dump(mode="json")
    assert first == second
    assert core.content_hash(first) == core.content_hash(second)


@pytest.mark.parametrize("model", MODELS, ids=_name)
def test_unknown_field_policy(model: type[BaseModel]) -> None:
    payload = {**SAMPLES[model], UNKNOWN: 1}
    mode = extra_mode(model)
    if mode == "forbid":
        with pytest.raises(ValidationError) as caught:
            model.model_validate(payload)
        assert any(error["type"] == "extra_forbidden" and error["loc"][-1] == UNKNOWN for error in caught.value.errors())
    elif mode == "allow":
        assert model.model_validate(payload).model_dump()[UNKNOWN] == 1
    else:
        assert UNKNOWN not in model.model_validate(payload).model_dump()


@pytest.mark.parametrize("model", AUTHOR_FACING, ids=_name)
def test_author_facing_contracts_forbid_unknown_fields(model: type[BaseModel]) -> None:
    assert issubclass(model, Contract)
    assert extra_mode(model) == "forbid"
    with pytest.raises(ValidationError):
        model.model_validate({**SAMPLES[model], UNKNOWN: 1})


@pytest.mark.parametrize(
    "model",
    [core.Observation, core.StepInfo, core.StepResult, core.SnapshotRef, core.EvaluationReport, core.TrajectoryStep, core.RunOutcome, core.RunRecord, core.StateDiff],
    ids=_name,
)
def test_runtime_records_tolerate_fields_from_newer_versions(model: type[BaseModel]) -> None:
    assert issubclass(model, Record)
    instance = model.model_validate({**SAMPLES[model], "added_in_a_newer_version": {"x": 1}})
    assert instance == model.model_validate(SAMPLES[model])


def test_nested_unknown_field_is_rejected_with_its_location() -> None:
    payload = json.loads(json.dumps(SAMPLES[core.TaskDefinition]))
    payload["limits"]["max_stepz"] = 3
    with pytest.raises(ValidationError) as caught:
        core.TaskDefinition.model_validate(payload)
    assert ("limits", "max_stepz") in [error["loc"] for error in caught.value.errors()]


def test_contracts_accept_field_names_and_aliases() -> None:
    by_alias = core.DatabaseSpec.model_validate({"schema": "db/schema.sql"})
    by_name = core.DatabaseSpec.model_validate({"schema_file": "db/schema.sql"})
    assert by_alias == by_name
    assert by_alias.schema_file == "db/schema.sql"
    assert by_alias.model_dump(by_alias=True)["schema"] == "db/schema.sql"


# --------------------------------------------------------------------------- unions
@pytest.mark.parametrize("verifier_type", sorted(VERIFIERS_BY_TYPE))
def test_verifier_union_round_trip(verifier_type: str) -> None:
    adapter: TypeAdapter[Any] = TypeAdapter(core.Verifier)
    instance = adapter.validate_python(VERIFIERS_BY_TYPE[verifier_type])
    assert instance.type == verifier_type
    assert adapter.validate_python(adapter.dump_python(instance)) == instance
    assert adapter.validate_json(adapter.dump_json(instance)) == instance


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ({"tool_name": "get_note", "arguments": {"note_id": "N-001"}}, core.ToolCallAction),
        ({"type": "tool_call", "tool_name": "get_note"}, core.ToolCallAction),
        ({"type": "final_answer", "content": "done"}, core.FinalAnswerAction),
    ],
)
def test_action_union_round_trip(payload: dict[str, Any], expected: type[BaseModel]) -> None:
    adapter: TypeAdapter[Any] = TypeAdapter(core.Action)
    instance = adapter.validate_python(payload)
    assert type(instance) is expected
    assert adapter.validate_python(adapter.dump_python(instance)) == instance
    assert adapter.validate_json(adapter.dump_json(instance)) == instance


def test_public_api_is_importable_from_the_package_root() -> None:
    for name in core.__all__:
        assert getattr(core, name) is not None
    assert {"TaskDefinition", "GymManifest", "ToolResult", "parse_action", "content_hash", "Verifier"} <= set(core.__all__)
