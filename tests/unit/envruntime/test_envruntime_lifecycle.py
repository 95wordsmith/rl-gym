"""Episode life cycle: reset → step → final answer / truncation / abort / close, and every state error."""

from __future__ import annotations

import re

import pytest
from envruntime_support import FAULTY_TOOLS, call, current_hash, data_of, error_of, note_titles
from pydantic import ValidationError
from rlgym_core import EpisodeConfig, FinalAnswerAction, GymEnv, Limits, ToolCallAction, ToolPolicy
from rlgym_envruntime import SUBMIT_TOOL_SPEC, EnvManager, EpisodeStateError

HEX64 = re.compile(r"[0-9a-f]{64}")
FINAL = {"type": "final_answer", "content": "done"}


def state_error(operation) -> EpisodeStateError:
    with pytest.raises(EpisodeStateError) as caught:
        operation()
    return caught.value


# --------------------------------------------------------------------------- reset
def test_environment_implements_the_uniform_episode_interface(env):
    assert isinstance(env, GymEnv)


def test_reset_returns_the_initial_observation(make_env, faulty_package):
    env = make_env()
    observation = env.reset(seed=0, episode_config=EpisodeConfig(user_prompt="Archive the agenda."))
    assert observation.kind == "initial" and observation.tool_name is None and observation.call_id is None
    assert observation.data["task_prompt"] == "Archive the agenda."
    info = observation.data["environment"]
    assert info == {
        "gym": {"id": "faulty", "name": "Faulty Notes (test fixture)", "version": "0.1.0", "domain": "testing"},
        "current_time": "2026-03-01T12:00:00Z",
        "time_advance_per_step_seconds": 60,
        "principal": {"user_id": "user_1", "user_ref": "users:user_1", "role": "editor", "name": "Ada Editor", "email": "ada@notes.example"},
        "instructions": faulty_package.instructions,
        "tools": FAULTY_TOOLS,
        "limits": {"max_steps": 30, "max_tool_calls": 40, "max_seconds": 300.0, "max_tokens": 100000},
        "writes_allowed": True,
    }
    assert observation.text.split("\n")[:6] == [
        "Task: Archive the agenda.",
        "",
        "Environment: Faulty Notes (test fixture) (faulty@0.1.0)",
        "Current time: 2026-03-01T12:00:00Z",
        "You are acting as Ada Editor (user_1), role: editor.",
        "",
    ]
    assert observation.text.endswith(faulty_package.instructions)
    assert env.describe() == info


def test_initial_observation_without_a_task_prompt(make_env):
    observation = make_env().reset()
    assert observation.data["task_prompt"] is None
    assert observation.text.startswith("Environment: Faulty Notes (test fixture) (faulty@0.1.0)\n")
    assert "Task:" not in observation.text


def test_status_after_reset(make_env):
    env = make_env()
    config = EpisodeConfig(user_prompt="x", limits=Limits(max_steps=5, max_tool_calls=7))
    env.reset(seed=42, episode_config=config)
    status = env.status
    assert (status.seed, status.step_index, status.tool_calls, status.status) == (42, 0, 0, "active")
    assert (status.termination_reason, status.final_answer, status.final_snapshot_hash) == (None, None, None)
    assert status.initial_time.isoformat() == "2026-03-01T12:00:00+00:00" and status.time_advance_per_step_seconds == 60
    assert (status.gym_id, status.gym_version) == ("faulty", "0.1.0")
    assert status.config == config
    assert status.principal["user_ref"] == "users:user_1" and status.principal["role"] == "editor"
    assert (status.shaping_total, status.per_step_shaping) == (0.0, [])
    assert HEX64.fullmatch(status.initial_snapshot_hash) and env.store.exists(status.initial_snapshot_hash)
    assert status.initial_snapshot_hash == current_hash(env)
    assert env.is_active is True and env.trajectory() == []


def test_reset_starts_from_the_seeded_state(env):
    assert env.db.scalar("SELECT COUNT(*) FROM notes") == 20
    assert env.db.scalar("SELECT COUNT(*) FROM note_log") == 6
    assert env.db.scalar("SELECT COUNT(*) FROM users") == 4
    assert env.diff().changes == [] and env.diff_summary().total_changes == 0


def test_reset_again_discards_the_previous_episode(env):
    first_hash = env.status.initial_snapshot_hash
    call(env, "create_note", title="temporary")
    call(env, "update_note", note_id="N-001", title="Renamed")
    env.step(FINAL)
    assert env.status.status == "terminated"
    env.reset(seed=9)
    assert env.is_active and (env.status.seed, env.status.step_index, env.status.tool_calls) == (9, 0, 0)
    assert env.status.final_answer is None and env.status.final_snapshot_hash is None
    assert env.trajectory() == [] and env.diff().changes == []
    assert "temporary" not in note_titles(env) and "Welcome to Notes" in note_titles(env)
    assert env.status.initial_snapshot_hash == first_hash, "same logical state → same content address"
    assert data_of(call(env, "create_note", title="again"))["note"]["id"] == "N-021", "id sequences start over"


def test_reset_can_change_the_configuration(env):
    env.reset(episode_config=EpisodeConfig(tool_policy=ToolPolicy(allow_writes=False)))
    assert error_of(call(env, "create_note", title="x"))["code"] == "WRITE_DISABLED"
    env.reset()
    assert call(env, "create_note", title="x").observation.data["ok"] is True


# --------------------------------------------------------------------------- step
def test_step_returns_observation_and_info(env):
    result = env.step({"tool_name": "create_note", "arguments": {"title": "Hello"}, "call_id": "call-1"})
    observation, info = result.observation, result.info
    assert (result.reward, result.terminated, result.truncated) == (0.0, False, False)
    assert (observation.kind, observation.tool_name, observation.call_id) == ("tool_result", "create_note", "call-1")
    assert observation.data["ok"] is True and observation.data["data"]["note"]["id"] == "N-021"
    assert observation.text.startswith('{"ok":true,"data":{"note":{"id":"N-021"')
    assert (info.step_index, info.tool_name, info.tool_status, info.error_code) == (0, "create_note", "ok", None)
    assert info.env_time.isoformat() == "2026-03-01T12:00:00+00:00"
    assert (info.steps_used, info.tool_calls_used) == (1, 1)
    assert (info.shaping_delta, info.shaping_reason, info.termination_reason, info.evaluation) == (0.0, None, None, None)
    assert info.gym_bugs == [] and info.duration_ms >= 0
    assert info.events == [
        {"event": "audit", "table": "note_log", "note_id": "N-021", "actor_id": "user_1", "action": "created", "at": "2026-03-01T12:00:00Z", "actor": "user_1"}
    ]
    assert info.state_diff.model_dump() == {
        "tables": {"note_log": {"inserted": 1, "updated": 0, "deleted": 0}, "notes": {"inserted": 1, "updated": 0, "deleted": 0}},
        "total_changes": 2,
    }
    assert info.step_changes == info.state_diff, "the first step changed everything that differs"


def test_a_step_tells_its_own_changes_from_those_before_it(env):
    def totals(result):
        return result.info.step_changes.total_changes, result.info.state_diff.total_changes

    assert totals(call(env, "get_note", note_id="N-001")) == (0, 0)
    assert totals(call(env, "create_note", title="one")) == (2, 2)
    assert totals(call(env, "get_note", note_id="N-001")) == (0, 2)
    assert totals(call(env, "create_note", title="two")) == (2, 4)
    assert totals(call(env, "create_note")) == (0, 4), "a refused call changes nothing"
    # Another process takes the episode up: what happened before it is still not its own change.
    env.release()
    env._present_dump = env._last_summary = env._initial_dump = None
    assert totals(call(env, "list_notes")) == (0, 4)
    env._present_dump = env._last_summary = None
    assert totals(call(env, "create_note", title="three")) == (2, 6)
    # Steps without a summary are not counted to the next one.
    env.step({"tool_name": "create_note", "arguments": {"title": "four"}}, summarize=False)
    assert totals(call(env, "create_note", title="five")) == (2, 10)


@pytest.mark.parametrize(
    "action",
    [
        {"tool_name": "get_note", "arguments": {"note_id": "N-001"}},
        {"type": "tool_call", "tool_name": "get_note", "arguments": {"note_id": "N-001"}},
        ToolCallAction(tool_name="get_note", arguments={"note_id": "N-001"}),
    ],
    ids=["bare-dict", "typed-dict", "model"],
)
def test_step_accepts_every_action_form(env, action):
    assert data_of(env.step(action))["note"]["title"] == "Welcome to Notes"


@pytest.mark.parametrize(
    "action",
    [{}, {"arguments": {}}, {"type": "nonsense", "tool_name": "get_note"}, {"tool_name": "get_note", "arguments": "not-an-object"}, {"tool_name": "get_note", "extra": 1}, None, "get_note", 7],
    ids=["empty", "no-tool-name", "unknown-type", "arguments-not-object", "unknown-field", "none", "string", "number"],
)
def test_malformed_action_is_rejected_without_consuming_a_step(env, action):
    with pytest.raises(ValidationError):
        env.step(action)
    assert (env.status.step_index, env.status.tool_calls) == (0, 0) and env.trajectory() == [] and env.is_active


def test_tool_errors_are_results_not_exceptions_and_count_as_steps(env):
    unknown = call(env, "no_such_tool")
    assert error_of(unknown)["code"] == "NOT_FOUND" and error_of(unknown)["message"] == "Unknown tool 'no_such_tool'."
    assert (unknown.info.tool_status, unknown.info.error_code, unknown.info.step_index) == ("error", "NOT_FOUND", 0)
    invalid = call(env, "get_note")
    assert (invalid.info.error_code, invalid.info.step_index) == ("VALIDATION_ERROR", 1)
    missing = call(env, "get_note", note_id="N-999")
    assert (missing.info.error_code, missing.info.step_index) == ("NOT_FOUND", 2)
    crashed = call(env, "crash")
    assert (crashed.info.error_code, crashed.info.step_index) == ("INTERNAL_ERROR", 3)
    assert "secret" not in crashed.observation.text
    assert not any(result.terminated or result.truncated for result in (unknown, invalid, missing, crashed))
    assert (env.status.step_index, env.status.tool_calls) == (4, 4) and env.is_active
    assert env.diff().changes == []


def test_unparsable_arguments_are_reported_to_the_model(env):
    result = env.step({"tool_name": "get_note", "arguments": {}, "argument_error": "Expecting value: line 1 column 1"})
    error = error_of(result)
    assert error["code"] == "VALIDATION_ERROR" and error["details"] == {"reason": "unparsable_arguments"}
    assert "could not be parsed as a JSON object: Expecting value: line 1 column 1" in error["message"]
    assert (result.info.tool_status, result.info.error_code, result.info.steps_used) == ("error", "VALIDATION_ERROR", 1)


def test_tool_specs_and_exposed_tools(env):
    assert [spec.name for spec in env.tool_specs()] == FAULTY_TOOLS
    assert [tool.name for tool in env.exposed_tools()] == FAULTY_TOOLS
    get_note = next(spec for spec in env.tool_specs() if spec.name == "get_note")
    assert get_note.input_schema["required"] == ["note_id"] and get_note.description


def test_policy_shapes_the_exposed_tools(make_env):
    env = make_env()
    env.reset(episode_config=EpisodeConfig(tool_policy=ToolPolicy(allowed_tools=["list_notes", "get_note", "create_note"], denied_tools=["create_note"])))
    assert [spec.name for spec in env.tool_specs()] == ["list_notes", "get_note"]
    assert env.describe()["tools"] == ["list_notes", "get_note"]
    denied = error_of(call(env, "create_note", title="x"))
    assert (denied["code"], denied["message"]) == ("PERMISSION_DENIED", "Tool 'create_note' is not available in this task.")
    assert denied["details"] == {"available_tools": ["list_notes", "get_note"]}
    hidden = make_env()
    hidden.reset(episode_config=EpisodeConfig(tool_policy=ToolPolicy(allow_writes=False, write_block_mode="hide")))
    assert [spec.name for spec in hidden.tool_specs()] == ["list_notes", "get_note", "bad_output", "huge_output", "non_dict_return", "slow_query", "read_only_violation", "bad_error_code"]
    assert hidden.describe()["writes_allowed"] is False


# --------------------------------------------------------------------------- final answer
def test_final_answer_terminates_the_episode(env):
    call(env, "create_note", title="work")
    result = env.step({"type": "final_answer", "content": "All done."})
    assert (result.terminated, result.truncated, result.reward) == (True, False, 0.0)
    assert result.observation.kind == "final" and result.observation.text == "Episode ended: final_answer."
    assert result.observation.data == {"termination_reason": "final_answer", "final_answer": "All done."}
    info = result.info
    assert (info.termination_reason, info.tool_name, info.tool_status, info.evaluation) == ("final_answer", None, None, None)
    assert (info.step_index, info.steps_used, info.tool_calls_used) == (1, 1, 1), "the answer itself is not a tool call"
    assert info.env_time.isoformat() == "2026-03-01T12:01:00+00:00"
    assert info.state_diff.total_changes == 2
    status = env.status
    assert (status.status, status.termination_reason, status.final_answer) == ("terminated", "final_answer", "All done.")
    assert HEX64.fullmatch(status.final_snapshot_hash) and env.store.exists(status.final_snapshot_hash)
    assert status.final_snapshot_hash == current_hash(env) != status.initial_snapshot_hash
    assert env.is_active is False


def test_final_answer_forms(make_env):
    for action, expected in (
        (FinalAnswerAction(type="final_answer", content="model form"), "model form"),
        ({"type": "final_answer"}, ""),
        ({"type": "final_answer", "content": ""}, ""),
    ):
        env = make_env()
        env.reset()
        assert env.step(action).observation.data["final_answer"] == expected
        assert env.status.final_answer == expected


def test_final_answer_without_any_work_leaves_the_state_untouched(env):
    result = env.step(FINAL)
    assert result.terminated and result.info.steps_used == 0 and result.info.state_diff.total_changes == 0
    assert env.status.final_snapshot_hash == env.status.initial_snapshot_hash


def test_finished_episode_rejects_further_actions(env):
    env.step(FINAL)
    for operation in (lambda: call(env, "list_notes"), lambda: env.step(FINAL), lambda: env.truncate("late"), lambda: env.abort("late")):
        error = state_error(operation)
        assert error.code == "EPISODE_OVER"
        assert str(error) == "episode is terminated (final_answer); call reset() to start a new one"
    assert env.status.termination_reason == "final_answer", "the original outcome is kept"
    assert env.db.scalar("SELECT COUNT(*) FROM notes") == 20, "reading the final state is still possible"
    assert env.diff().changes == [] and env.trajectory() == []


# --------------------------------------------------------------------------- submit tool
def test_submit_tool_is_only_offered_when_enabled(make_env):
    plain = make_env()
    plain.reset()
    assert "submit_final_answer" not in [spec.name for spec in plain.tool_specs()]
    result = call(plain, "submit_final_answer", answer="hi")
    assert error_of(result)["code"] == "NOT_FOUND" and not result.terminated and plain.is_active

    enabled = make_env()
    observation = enabled.reset(episode_config=EpisodeConfig(enable_submit_tool=True))
    assert [spec.name for spec in enabled.tool_specs()] == [*FAULTY_TOOLS, "submit_final_answer"]
    assert enabled.tool_specs()[-1] == SUBMIT_TOOL_SPEC
    assert observation.data["environment"]["tools"][-1] == "submit_final_answer"
    assert SUBMIT_TOOL_SPEC.input_schema["required"] == ["answer"]


@pytest.mark.parametrize(
    ("arguments", "answer"),
    [({"answer": "The note is archived."}, "The note is archived."), ({}, ""), ({"answer": 42}, "42"), ({"answer": None}, "None"), ({"answer": "x", "extra": 1}, "x")],
    ids=["text", "missing", "number", "null", "extra-argument"],
)
def test_submit_tool_ends_the_episode_with_the_answer(make_env, arguments, answer):
    env = make_env()
    env.reset(episode_config=EpisodeConfig(enable_submit_tool=True))
    call(env, "get_note", note_id="N-001")
    result = env.step({"tool_name": "submit_final_answer", "arguments": arguments, "call_id": "c9"})
    assert result.terminated and result.observation.kind == "final"
    assert result.observation.data == {"termination_reason": "final_answer", "final_answer": answer}
    assert (env.status.status, env.status.final_answer, env.status.tool_calls) == ("terminated", answer, 1)
    assert [row["tool_name"] for row in env.trajectory()] == ["get_note"], "the submit call is not recorded as a tool step"


def test_submit_tool_works_even_when_the_tool_call_budget_is_used_up(make_env):
    env = make_env()
    env.reset(episode_config=EpisodeConfig(enable_submit_tool=True, limits=Limits(max_tool_calls=1)))
    call(env, "get_note", note_id="N-001")
    result = call(env, "submit_final_answer", answer="in time")
    assert (result.terminated, result.truncated) == (True, False)


# --------------------------------------------------------------------------- limits
def test_tool_call_limit_truncates_the_episode(make_env):
    env = make_env()
    env.reset(episode_config=EpisodeConfig(limits=Limits(max_tool_calls=2)))
    assert not call(env, "create_note", title="one").truncated
    assert not call(env, "create_note", title="two").truncated
    before = current_hash(env)
    result = call(env, "create_note", title="three")
    assert (result.truncated, result.terminated) == (True, False)
    assert result.observation.kind == "final" and result.observation.text == "Episode ended: max_tool_calls."
    assert result.observation.data == {"termination_reason": "max_tool_calls", "final_answer": None}
    assert (result.info.termination_reason, result.info.steps_used, result.info.tool_calls_used) == ("max_tool_calls", 2, 2)
    assert current_hash(env) == before and "three" not in note_titles(env), "the call over the limit is not executed"
    assert len(env.trajectory()) == 2
    assert (env.status.status, env.status.termination_reason) == ("truncated", "max_tool_calls")
    assert env.status.final_snapshot_hash == before
    assert state_error(lambda: call(env, "list_notes")).code == "EPISODE_OVER"
    assert str(state_error(lambda: call(env, "list_notes"))) == "episode is truncated (max_tool_calls); call reset() to start a new one"


def test_failed_calls_count_against_the_tool_call_limit(make_env):
    env = make_env()
    env.reset(episode_config=EpisodeConfig(limits=Limits(max_tool_calls=2)))
    call(env, "no_such_tool")
    call(env, "get_note")
    assert call(env, "list_notes").truncated


def test_zero_tool_calls_allowed(make_env):
    env = make_env()
    env.reset(episode_config=EpisodeConfig(limits=Limits(max_tool_calls=0)))
    result = call(env, "list_notes")
    assert result.truncated and result.info.termination_reason == "max_tool_calls" and env.trajectory() == []


def test_final_answer_is_accepted_at_the_limit(make_env):
    env = make_env()
    env.reset(episode_config=EpisodeConfig(limits=Limits(max_tool_calls=1, max_steps=1)))
    call(env, "list_notes")
    result = env.step(FINAL)
    assert (result.terminated, result.truncated) == (True, False)


def test_step_limit_truncates_direct_drivers(make_env):
    env = make_env()
    env.reset(episode_config=EpisodeConfig(limits=Limits(max_steps=2)))
    call(env, "list_notes")
    call(env, "list_notes")
    result = call(env, "list_notes")
    assert result.truncated and result.info.termination_reason == "max_steps"
    assert (env.status.status, env.status.termination_reason, env.status.step_index) == ("truncated", "max_steps", 2)


def test_step_limit_can_be_left_to_the_agent_loop(make_env):
    env = make_env()
    env.reset(episode_config=EpisodeConfig(limits=Limits(max_steps=2), enforce_step_limit=False))
    results = [call(env, "list_notes") for _ in range(5)]
    assert not any(result.truncated for result in results) and env.status.step_index == 5


def test_tool_call_limit_is_reported_before_the_step_limit(make_env):
    env = make_env()
    env.reset(episode_config=EpisodeConfig(limits=Limits(max_steps=1, max_tool_calls=1)))
    call(env, "list_notes")
    assert call(env, "list_notes").info.termination_reason == "max_tool_calls"


# --------------------------------------------------------------------------- truncate / abort / close
def test_truncate_ends_the_episode_with_a_final_snapshot(env):
    call(env, "create_note", title="half way")
    result = env.truncate("timeout")
    assert (result.truncated, result.terminated) == (True, False)
    assert result.observation.data == {"termination_reason": "timeout", "final_answer": None}
    assert (env.status.status, env.status.termination_reason) == ("truncated", "timeout")
    assert env.status.final_snapshot_hash == current_hash(env)
    assert state_error(lambda: env.truncate("again")).code == "EPISODE_OVER"


def test_abort_closes_without_a_verdict(env):
    call(env, "create_note", title="half way")
    result = env.abort("cancelled")
    assert (result.truncated, result.terminated, result.reward) == (False, False, 0.0)
    assert result.observation.text == "Episode ended: cancelled." and result.info.evaluation is None
    assert (env.status.status, env.status.termination_reason) == ("closed", "cancelled")
    error = state_error(lambda: call(env, "list_notes"))
    assert error.code == "EPISODE_OVER" and str(error) == "episode is closed (cancelled); call reset() to start a new one"


def test_close_ends_an_active_episode_without_snapshot(env):
    call(env, "create_note", title="x")
    env.close()
    assert (env.status.status, env.status.termination_reason, env.status.final_snapshot_hash) == ("closed", "closed", None)
    assert state_error(lambda: call(env, "list_notes")).code == "EPISODE_OVER"
    assert state_error(env.episode_view).code == "NOT_FINISHED"
    env.close()  # closing twice is harmless
    assert env.status.status == "closed"
    env.reset()
    assert env.is_active, "a closed instance can be reset again"


def test_close_keeps_the_outcome_of_a_finished_episode(env):
    env.step(FINAL)
    final_hash = env.status.final_snapshot_hash
    env.close()
    assert (env.status.status, env.status.termination_reason, env.status.final_snapshot_hash) == ("terminated", "final_answer", final_hash)


def test_close_before_reset_is_harmless(make_env):
    env = make_env()
    env.close()
    env.close()
    assert not env.db_path.exists()


def test_release_only_drops_the_connection(env):
    call(env, "create_note", title="kept")
    env.release()
    env.release()
    assert env.is_active and "kept" in note_titles(env)
    assert data_of(call(env, "create_note", title="after release"))["note"]["id"] == "N-022"


# --------------------------------------------------------------------------- state errors
def test_everything_but_reset_and_close_requires_a_reset(make_env):
    env = make_env()
    operations = {
        "db": lambda: env.db,
        "status": lambda: env.status,
        "principal": lambda: env.principal,
        "executor": lambda: env.executor,
        "clock": env.clock,
        "describe": env.describe,
        "tool_specs": env.tool_specs,
        "exposed_tools": env.exposed_tools,
        "step": lambda: call(env, "list_notes"),
        "final": lambda: env.step(FINAL),
        "truncate": lambda: env.truncate("x"),
        "abort": lambda: env.abort("x"),
        "trajectory": env.trajectory,
        "state_snapshot": env.state_snapshot,
        "diff": env.diff,
        "diff_summary": env.diff_summary,
        "episode_view": env.episode_view,
        "initial_observation": env.initial_observation,
    }
    for name, operation in operations.items():
        error = state_error(operation)
        assert error.code == "NOT_RESET", name
        assert "reset" in str(error), name
    assert env.is_active is False and not env.db_path.exists()
    assert isinstance(state_error(lambda: env.status), RuntimeError)


def test_episode_view_needs_a_finished_episode(env):
    error = state_error(env.episode_view)
    assert error.code == "NOT_FINISHED" and str(error) == "episode has no final snapshot yet"
    call(env, "create_note", title="x")
    env.step(FINAL)
    view = env.episode_view()
    assert view.package is env.package and view.store is env.store
    assert (view.initial_hash, view.final_hash) == (env.status.initial_snapshot_hash, env.status.final_snapshot_hash)
    assert view.status.final_answer == "done" and view.principal.user_id == "user_1"
    assert [row["tool_name"] for row in view.trajectory] == ["create_note"]


# --------------------------------------------------------------------------- trajectory
def test_trajectory_records_every_tool_call(env):
    call(env, "create_note", title="Hello")
    env.step({"tool_name": "get_note", "arguments": {"note_id": "N-999"}, "call_id": "second"})
    call(env, "list_notes", status="archived", page_size=2)
    rows = env.trajectory()
    assert [row["step"] for row in rows] == [0, 1, 2]
    assert [row["tool_name"] for row in rows] == ["create_note", "get_note", "list_notes"]
    assert [row["tool_call_id"] for row in rows] == [None, "second", None]
    assert [row["status"] for row in rows] == ["ok", "error", "ok"]
    assert [row["error_code"] for row in rows] == [None, "NOT_FOUND", None]
    assert [row["env_time"] for row in rows] == ["2026-03-01T12:00:00Z", "2026-03-01T12:01:00Z", "2026-03-01T12:02:00Z"]
    assert all(row["type"] == "tool_call" and row["reward_shaping_delta"] == 0.0 and row["duration_ms"] >= 0 for row in rows)
    assert rows[0]["arguments"] == {"title": "Hello"} and rows[0]["result"]["data"]["note"]["id"] == "N-021"
    assert rows[0]["events"][0]["action"] == "created" and rows[1]["events"] == []
    assert rows[1]["result"]["error"]["code"] == "NOT_FOUND"
    assert rows[2]["arguments"] == {"status": "archived", "page_size": 2}
    assert rows[2]["result"]["meta"]["total"] == 4 and len(rows[2]["result"]["data"]["notes"]) == 2
    assert set(rows[0]) == {"step", "type", "tool_name", "tool_call_id", "arguments", "result", "status", "error_code", "env_time", "duration_ms", "reward_shaping_delta", "events"}


def test_trajectory_matches_the_step_results(env):
    results = [call(env, "get_note", note_id="N-001"), call(env, "crash"), call(env, "huge_output", items=500)]
    for row, result in zip(env.trajectory(), results, strict=True):
        assert row["result"] == result.observation.data
        assert row["status"] == result.info.tool_status and row["error_code"] == result.info.error_code
    assert results[2].observation.data["meta"]["truncated"] is True


# --------------------------------------------------------------------------- re-attach (D-06)
def test_second_manager_continues_a_running_episode(fresh_manager, faulty_registry):
    first = fresh_manager.create("faulty", instance_id="shared")
    first.reset(seed=11, episode_config=EpisodeConfig(user_prompt="continue me", limits=Limits(max_tool_calls=3)))
    assert data_of(call(first, "create_note", title="from the first process"))["note"]["id"] == "N-021"
    first.release()

    second_manager = EnvManager(fresh_manager.data_dir, faulty_registry)
    second = second_manager.open("shared")
    assert second is not first and second.is_active
    status = second.status
    assert (status.seed, status.step_index, status.tool_calls, status.config.user_prompt) == (11, 1, 1, "continue me")
    assert second.principal.user_ref == "users:user_1" and second.describe()["current_time"] == "2026-03-01T12:01:00Z"
    created = call(second, "create_note", title="from the second process")
    assert data_of(created)["note"]["id"] == "N-022", "the id sequence continues"
    assert data_of(created)["note"]["created_at"] == "2026-03-01T12:01:00Z", "…and so does the clock"
    assert (created.info.step_index, created.info.tool_calls_used) == (1, 2)
    assert created.info.state_diff.tables["notes"].inserted == 2, "the diff is still against the episode's initial state"
    assert created.info.step_changes.tables["notes"].inserted == 1
    call(second, "list_notes")
    assert call(second, "list_notes").truncated, "limits are part of the persisted episode"
    second.release()

    third = EnvManager(fresh_manager.data_dir, faulty_registry).open("shared")
    assert (third.status.status, third.status.termination_reason, third.is_active) == ("truncated", "max_tool_calls", False)
    assert [row["tool_name"] for row in third.trajectory()] == ["create_note", "create_note", "list_notes"]
    assert state_error(lambda: call(third, "list_notes")).code == "EPISODE_OVER"
    assert [change.pk for change in third.diff().changes if change.table == "notes"] == ["N-021", "N-022"]
    third.release()


def test_attached_environment_keeps_policy_and_principal(fresh_manager, faulty_registry):
    from rlgym_core import ActingPrincipal

    config = EpisodeConfig(acting_principal_override=ActingPrincipal(user_ref="users:user_3"), tool_policy=ToolPolicy(denied_tools=["delete_note"]), validate_outputs=True)
    env = fresh_manager.create("faulty", instance_id="policy")
    env.reset(episode_config=config)
    env.release()
    attached = EnvManager(fresh_manager.data_dir, faulty_registry).open("policy")
    assert attached.principal.user_id == "user_3" and attached.status.config == config
    assert "delete_note" not in [spec.name for spec in attached.tool_specs()]
    assert data_of(call(attached, "create_note", title="mine"))["note"]["owner_id"] == "user_3"
    assert call(attached, "bad_output").info.gym_bugs, "validation mode survives the re-attach"
    attached.close()


def test_attached_environment_draws_the_same_random_values(fresh_manager, faulty_registry, make_env):
    reference = make_env()
    reference.reset(seed=21)
    call(reference, "list_notes")
    expected = data_of(call(reference, "uses_rng_and_ids"))

    env = fresh_manager.create("faulty", instance_id="rng")
    env.reset(seed=21)
    call(env, "list_notes")
    env.release()
    attached = EnvManager(fresh_manager.data_dir, faulty_registry).open("rng")
    assert data_of(call(attached, "uses_rng_and_ids")) == expected
    attached.close()


def test_finished_episode_can_be_inspected_after_reopening(fresh_manager):
    env = fresh_manager.create("faulty", instance_id="done")
    env.reset()
    call(env, "update_note", note_id="N-008", status="archived")
    env.step({"type": "final_answer", "content": "archived"})
    expected = (env.status.initial_snapshot_hash, env.status.final_snapshot_hash)
    env.close()
    reopened = fresh_manager.open("done")
    view = reopened.episode_view()
    assert (view.initial_hash, view.final_hash) == expected and view.status.final_answer == "archived"
    assert [(change.table, change.op, change.pk) for change in reopened.diff().changes] == [("note_log", "insert", None), ("notes", "update", "N-008")]
    reopened.release()


def test_closing_waits_for_the_step_that_is_still_running(fresh_manager, monkeypatch):
    """A cancelled run is cleaned up from another thread while its tool call is still in flight.

    Closing a SQLite connection that is executing a statement crashes the interpreter, so the clean-up
    has to queue behind the step instead of pulling the database away from under it.
    """
    import threading
    from concurrent.futures import ThreadPoolExecutor

    env = fresh_manager.create("faulty", instance_id="busy")
    env.reset()
    inside, may_finish = threading.Event(), threading.Event()
    run_tool = env.executor.execute

    def slow_tool(*args, **kwargs):
        inside.set()
        assert may_finish.wait(30)
        return run_tool(*args, **kwargs)

    monkeypatch.setattr(env.executor, "execute", slow_tool)
    with ThreadPoolExecutor(max_workers=2) as pool:
        step = pool.submit(call, env, "update_note", note_id="N-008", status="archived")
        assert inside.wait(30)
        closing = pool.submit(env.close)
        with pytest.raises(TimeoutError):
            closing.result(timeout=0.3)  # still queued behind the step
        may_finish.set()
        result = step.result(timeout=30)
        closing.result(timeout=30)
    assert data_of(result)["note"]["status"] == "archived"  # the step finished on an open database
    assert env.status.status == "closed"
    assert state_error(lambda: call(env, "list_notes")).code == "EPISODE_OVER"
    env.release()
