"""Ready-made tool arguments (D-66): built from examples, test cases and schemas, tried on the database, undone."""

from __future__ import annotations

import pytest
from envruntime_support import call, current_hash, data_of
from rlgym_core import EpisodeConfig, ToolPolicy
from rlgym_envruntime import DatabaseSource, environment_samples, sample_object, tool_samples


@pytest.fixture
def env(helpdesk_package, tmp_path):
    from rlgym_envruntime import EnvManager, GymRegistry

    registry = GymRegistry(None, None)
    registry.add(helpdesk_package)
    environment = EnvManager(tmp_path, registry).create("helpdesk")
    environment.reset(seed=0, episode_config=EpisodeConfig())
    yield environment
    environment.close()


def test_the_first_sample_can_be_executed_as_it_is(env):
    result = environment_samples(env, "set_ticket_priority")
    first = result["samples"][0]
    assert first["works"] is True and first["before"] == [] and first["arguments"]
    assert data_of(call(env, "set_ticket_priority", **first["arguments"]))
    assert {error["code"] for error in result["errors"]} >= {"NOT_FOUND"}


def test_trying_a_sample_leaves_no_trace(env):
    before, step = current_hash(env), env.status.step_index
    outcome = env.rehearse("set_ticket_priority", environment_samples(env, "set_ticket_priority")["samples"][0]["arguments"])
    assert outcome.status == "ok" and outcome.wrote  # it really ran …
    assert current_hash(env) == before and env.status.step_index == step and env.trajectory() == []  # … and was undone


def test_a_rehearsal_reports_the_same_refusals_as_a_call(env):
    assert env.rehearse("set_ticket_priority", {"ticket_id": "T-0", "priority": "urgent"}).error_code == "NOT_FOUND"
    assert env.rehearse("set_ticket_priority", {"nonsense": 1}).error_code == "VALIDATION_ERROR"


def test_a_refused_sample_says_why(env):
    env.reset(seed=0, episode_config=EpisodeConfig(tool_policy=ToolPolicy(allow_writes=False)))
    first = environment_samples(env, "set_ticket_priority")["samples"][0]
    assert first["works"] is False and first["note"].startswith("Refused as it stands: ") and "WRITE_DISABLED" in first["note"]


def test_without_a_live_environment_nothing_is_tried(env, helpdesk_package):
    samples = tool_samples(helpdesk_package, "set_ticket_priority", DatabaseSource(env.db, env.principal))["samples"]
    assert samples and all(sample["works"] is None for sample in samples)
    with pytest.raises(KeyError):
        tool_samples(helpdesk_package, "no_such_tool", env)


def test_values_built_from_a_schema_respect_it():
    schema = {
        "type": "object",
        "properties": {
            "email": {"type": "string", "format": "email"},
            "day": {"type": "string", "format": "date"},
            "code": {"type": "string", "pattern": "^[A-Z]{3}$"},
            "level": {"anyOf": [{"type": "string", "enum": ["low", "high"]}, {"type": "null"}], "default": None},
            "count": {"type": "integer", "minimum": 5, "maximum": 9},
            "lines": {"type": "array", "minItems": 2, "items": {"$ref": "#/$defs/Line"}},
            "note": {"type": "string", "maxLength": 4},
        },
        "required": ["email", "day", "code", "level", "count", "lines"],
        "$defs": {"Line": {"type": "object", "properties": {"sku": {"type": "string"}, "extra": {"type": "string"}}, "required": ["sku"]}},
    }
    value = sample_object(schema)
    assert value == {"email": "person@example.com", "day": "2026-01-15", "code": "USD", "level": "low", "count": 5, "lines": [{"sku": "Example sku"}, {"sku": "Example sku"}]}
    assert sample_object(schema, everything=True)["note"] == "Exam"
