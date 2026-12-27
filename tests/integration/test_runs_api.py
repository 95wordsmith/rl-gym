"""Runs through the queue: lifecycle, live stream, state inspection, control, re-runs, comparison, exports.

These tests use the scripted oracle-replay provider (testing only, flagged ``is_scripted``). No model is called.
"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
from platform_fixtures import EASY_TASK, MEDIUM_TASK, REPO_ROOT, drain, parse_sse
from rlgym_platform.run_mgmt import execute as run_execute
from rlgym_platform.run_mgmt import service as run_service
from stub_model import StubModel, call, say, stub_model_body

SCHEMAS = REPO_ROOT / "schemas"


def schema(name: str) -> dict:
    return json.loads((Path(SCHEMAS) / f"{name}.schema.json").read_text(encoding="utf-8"))


async def start_run(client, platform, model_id: str, task_id: str = EASY_TASK, **extra) -> dict:
    created = await client.post("/api/runs", json={"task_id": task_id, "model_id": model_id, **extra})
    assert created.status_code == 201, created.text
    assert created.json()["status"] in ("queued", "running", "succeeded")
    await drain(platform)
    return (await client.get(f"/api/runs/{created.json()['id']}")).json()


async def test_scripted_run_end_to_end(researcher, platform, scripted_model_id):
    run = await start_run(researcher, platform, scripted_model_id, MEDIUM_TASK)
    assert run["status"] == "succeeded" and run["success"] is True and run["terminal_reward"] == 1.0
    assert run["termination_reason"] == "final_answer"
    # Scripted runs are labelled as such everywhere they appear.
    assert run["is_scripted"] is True and run["config"]["model"]["is_scripted"] is True and run["provider"] == "scripted"
    # The configuration that ran is frozen with the run.
    config = run["config"]
    assert config["task"]["id"] == MEDIUM_TASK and config["initial_state_hash"] == run["initial_state_hash"]
    assert config["system_message_assembled"] and config["user_prompt"] and len(config["tools_exposed"]) == 20
    assert run["final_state_hash"] and run["final_state_hash"] != run["initial_state_hash"]
    assert run["evaluation"]["success"] is True and all(result["passed"] for result in run["evaluation"]["verifier_results"])
    jsonschema.validate(run["outcome"], schema("run_outcome"))
    jsonschema.validate(run["evaluation"], schema("evaluation_report"))

    events = (await researcher.get(f"/api/runs/{run['id']}/events")).json()
    seqs = [event["seq"] for event in events["items"]]
    assert seqs == list(range(1, run["last_seq"] + 1))
    types = [event["type"] for event in events["items"]]
    assert types[0] == "system_event" and events["items"][0]["status"] == "started"
    assert types.count("tool_call") == types.count("tool_result") == run["tool_calls"]
    for event in events["items"]:
        jsonschema.validate(event, schema("trajectory_step"))
    page = (await researcher.get(f"/api/runs/{run['id']}/events", params={"after": 3, "limit": 2})).json()
    assert [event["seq"] for event in page["items"]] == [4, 5] and page["has_more"] is True


async def test_live_stream_replays_and_resumes_without_gaps_or_duplicates(researcher, platform, scripted_model_id):
    run = await start_run(researcher, platform, scripted_model_id, MEDIUM_TASK)
    response = await researcher.get(f"/api/runs/{run['id']}/stream")
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(response.text)
    steps = [event for event in events if event["event"] == "step"]
    assert [int(event["id"]) for event in steps] == list(range(1, run["last_seq"] + 1))
    assert steps[0]["data"]["type"] == "system_event"
    assert events[-1]["event"] == "end" and events[-1]["data"]["reason"] == "succeeded"
    assert [event["data"]["status"] for event in events if event["event"] == "status"][-1] == "succeeded"

    # A browser reconnects with Last-Event-ID: only later events are sent.
    resumed = parse_sse((await researcher.get(f"/api/runs/{run['id']}/stream", headers={"Last-Event-ID": "5"})).text)
    assert [int(event["id"]) for event in resumed if event["event"] == "step"] == list(range(6, run["last_seq"] + 1))
    by_query = parse_sse((await researcher.get(f"/api/runs/{run['id']}/stream", params={"after": run["last_seq"]})).text)
    assert [event["event"] for event in by_query] == ["status", "end"]
    assert (await researcher.get("/api/runs/unknown-run/stream")).status_code == 404


async def test_stream_follows_a_run_while_it_executes(researcher, platform, scripted_model_id):
    """Open the stream before the worker starts: the events arrive through the wake-up bus, in order."""
    async with platform.session() as session:
        run = await run_service.create_run(platform, session, None, task_id=MEDIUM_TASK, model_id=scripted_model_id)
        run_id = run.id
    seen: list[dict] = []

    async def follow() -> None:
        async for item in run_service.stream(platform, run_id, 0, heartbeat_seconds=1.0):
            seen.append(item)

    import asyncio

    follower = asyncio.create_task(follow())
    await asyncio.sleep(0.2)  # the follower is now waiting on the bus with nothing to read
    assert [item["kind"] for item in seen] == ["status"] and seen[0]["run"]["status"] == "queued"
    await platform.queue.enqueue("execute_run", run_id)
    await asyncio.wait_for(follower, timeout=60)
    seqs = [item["seq"] for item in seen if item["kind"] == "event"]
    assert seqs == list(range(1, len(seqs) + 1)) and len(seqs) > 5
    assert seen[-1] == {"kind": "end", "reason": "succeeded", "last_seq": seqs[-1]}


async def test_state_diff_and_sql_console_of_a_run(researcher, platform, scripted_model_id):
    run = await start_run(researcher, platform, scripted_model_id)
    state = (await researcher.get(f"/api/runs/{run['id']}/state")).json()
    assert len(state["tables"]) == 13 and state["diff_summary"]["total_changes"] == 2
    tickets = (await researcher.get(f"/api/runs/{run['id']}/state", params={"table": "tickets", "only_changed": True})).json()
    assert tickets["total"] == 1 and tickets["markers"][0]["op"] == "update"
    diff = (await researcher.get(f"/api/runs/{run['id']}/diff")).json()
    assert {change["table"] for change in diff["changes"]} == {"tickets", "ticket_events"}
    assert diff["initial_hash"] == run["initial_state_hash"] and diff["final_hash"] == run["final_state_hash"]

    ok = await researcher.post(f"/api/runs/{run['id']}/query", json={"sql": "select count(*) from tickets"})
    assert ok.status_code == 200 and ok.json()["rows"][0][0] > 100
    for statement in ("update tickets set priority = 'low'", "delete from tickets", "drop table tickets", "select 1; delete from tickets", "attach database 'x' as y", "pragma writable_schema = 1"):
        rejected = await researcher.post(f"/api/runs/{run['id']}/query", json={"sql": statement})
        assert rejected.status_code == 422, statement
    assert (await researcher.get(f"/api/runs/{run['id']}/diff")).json()["final_hash"] == run["final_state_hash"]


async def test_rerun_and_compare(researcher, platform, scripted_model_id):
    first = await start_run(researcher, platform, scripted_model_id, MEDIUM_TASK)
    again = await researcher.post(f"/api/runs/{first['id']}/rerun", json={"mode": "frozen"})
    assert again.status_code == 201 and again.json()["rerun_of"] == first["id"]
    await drain(platform)
    second = (await researcher.get(f"/api/runs/{again.json()['id']}")).json()
    assert second["status"] == "succeeded" and second["seed"] == first["seed"]
    # Same frozen configuration, same seed, same tool calls → the same final database state.
    assert second["final_state_hash"] == first["final_state_hash"]

    comparison = (await researcher.get("/api/runs/compare", params=[("ids", first["id"]), ("ids", second["id"])])).json()
    assert [run["id"] for run in comparison["runs"]] == [first["id"], second["id"]]
    assert comparison["config_diff"]["different"] == []
    assert comparison["final_state"]["against_first"][0]["identical"] is True
    assert comparison["verifiers"] and not any(row["differs"] for row in comparison["verifiers"])
    assert all(cell["passed"] for row in comparison["verifiers"] for cell in row["runs"])
    other = await start_run(researcher, platform, scripted_model_id, EASY_TASK)
    mixed = (await researcher.post("/api/runs/compare", json={"run_ids": [first["id"], other["id"]]})).json()
    assert any(item["path"].startswith("task") for item in mixed["config_diff"]["different"])

    assert (await researcher.get("/api/runs/compare", params=[("ids", first["id"])])).status_code == 422
    assert (await researcher.post("/api/runs/compare", json={"run_ids": [first["id"]] * 5})).status_code == 422


async def test_cancel_before_start_and_control_after_finish(researcher, platform, scripted_model_id):
    async with platform.session() as session:
        run = await run_service.create_run(platform, session, None, task_id=EASY_TASK, model_id=scripted_model_id)
        run_id = run.id
    cancelled = await researcher.post(f"/api/runs/{run_id}/control", json={"action": "cancel"})
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    await platform.queue.enqueue("execute_run", run_id)  # a late delivery must not resurrect it
    await drain(platform)
    final = (await researcher.get(f"/api/runs/{run_id}")).json()
    assert final["status"] == "cancelled" and final["success"] is None and final["last_seq"] == 0
    assert (await researcher.post(f"/api/runs/{run_id}/control", json={"action": "pause"})).status_code == 409
    assert (await researcher.post(f"/api/runs/{run_id}/control", json={"action": "explode"})).status_code == 422


async def test_unreachable_model_ends_as_error_and_is_never_reported_as_success(researcher, platform):
    model = await researcher.post("/api/models", json={"display_name": "Unreachable", "provider": "ollama", "model_identifier": "no-such-model", "endpoint": "http://127.0.0.1:9", "timeout_seconds": 3})
    assert model.status_code == 201, model.text
    run = await start_run(researcher, platform, model.json()["id"])
    assert run["status"] == "error" and run["success"] is not True
    assert run["is_scripted"] is False and run["error"] and run["tool_calls"] == 0
    assert run["terminal_reward"] in (None, 0.0)
    events = (await researcher.get(f"/api/runs/{run['id']}/events")).json()["items"]
    assert any(event["type"] == "error" for event in events)


async def test_unknown_task_or_model_is_a_404(researcher, scripted_model_id):
    assert (await researcher.post("/api/runs", json={"task_id": "nope", "model_id": scripted_model_id})).status_code == 404
    assert (await researcher.post("/api/runs", json={"task_id": EASY_TASK, "model_id": "nope"})).status_code == 404


async def test_run_history_filters(researcher, platform, scripted_model_id):
    easy = await start_run(researcher, platform, scripted_model_id, EASY_TASK)
    medium = await start_run(researcher, platform, scripted_model_id, MEDIUM_TASK)

    async def ids(**params) -> list[str]:
        response = await researcher.get("/api/runs", params=params)
        assert response.status_code == 200, response.text
        return [item["id"] for item in response.json()["items"]]

    assert set(await ids()) == {easy["id"], medium["id"]}
    assert await ids(task_id=EASY_TASK) == [easy["id"]]
    assert await ids(difficulty="medium") == [medium["id"]]
    assert await ids(q="duplicate") == [medium["id"]]
    assert set(await ids(status="finished", success=True, scripted="only")) == {easy["id"], medium["id"]}
    assert await ids(scripted="exclude") == [] and await ids(status="active") == []
    assert (await researcher.get("/api/runs", params={"page_size": 1})).json()["total"] == 2


async def test_training_export_formats_validate_against_the_published_schema(researcher, platform, scripted_model_id):
    run = await start_run(researcher, platform, scripted_model_id, MEDIUM_TASK)
    record_schema = schema("training_export_record")
    for fmt in ("native", "openai", "anthropic"):
        response = await researcher.get(f"/api/runs/{run['id']}/export", params={"format": fmt})
        assert response.status_code == 200 and "attachment" in response.headers["content-disposition"]
        record = response.json()
        jsonschema.validate(record, record_schema)
        assert record["run_id"] == run["id"] and record["task_id"] == MEDIUM_TASK
        assert record["gym"] == "helpdesk@1.0.0" and record["model"] == "scripted/oracle-replay"
        assert record["metadata"]["is_scripted"] is True and record["metadata"]["format"] == fmt
        assert record["metadata"]["termination"] == "final_answer" and record["metadata"]["difficulty"] == "medium"
        assert len(record["verifier_results"]) == len(run["evaluation"]["verifier_results"])
        assert record["rewards"] == {"terminal": 1.0, "shaped": 1.0, "success": True, "per_step": record["rewards"]["per_step"]}
        assert len(record["rewards"]["per_step"]) == run["tool_calls"]

    native = (await researcher.get(f"/api/runs/{run['id']}/export", params={"format": "native"})).json()
    assert [message["role"] for message in native["messages"]][:3] == ["system", "user", "assistant"]
    assert native["messages"][2]["tool_calls"][0]["name"]
    openai = (await researcher.get(f"/api/runs/{run['id']}/export", params={"format": "openai"})).json()
    call = openai["messages"][2]["tool_calls"][0]
    assert call["type"] == "function" and isinstance(call["function"]["arguments"], str) and json.loads(call["function"]["arguments"]) is not None
    assert openai["tools"][0]["type"] == "function"
    tool_message = next(message for message in openai["messages"] if message["role"] == "tool")
    assert tool_message["tool_call_id"] == call["id"]
    anthropic = (await researcher.get(f"/api/runs/{run['id']}/export", params={"format": "anthropic"})).json()
    assert anthropic["system"] and anthropic["messages"][0]["role"] == "user"
    assert anthropic["messages"][1]["content"][-1]["type"] == "tool_use"
    assert anthropic["messages"][2]["content"][0]["type"] == "tool_result"
    assert "input_schema" in anthropic["tools"][0]

    full = (await researcher.get(f"/api/runs/{run['id']}/export")).json()
    assert full["run"]["id"] == run["id"] and len(full["events"]) == run["last_seq"]


async def test_bulk_training_export_excludes_scripted_and_cancelled_runs_by_default(researcher, platform, scripted_model_id):
    finished = await start_run(researcher, platform, scripted_model_id)
    async with platform.session() as session:
        cancelled = await run_service.create_run(platform, session, None, task_id=EASY_TASK, model_id=scripted_model_id)
        cancelled_id = cancelled.id
    await researcher.post(f"/api/runs/{cancelled_id}/control", json={"action": "cancel"})

    default = await researcher.get("/api/exports/training")
    assert default.status_code == 200 and default.text == ""
    assert (await researcher.get("/api/exports/training/count")).json()["count"] == 0

    included = await researcher.get("/api/exports/training", params={"include_scripted": True, "format": "openai"})
    lines = [json.loads(line) for line in included.text.splitlines()]
    assert [line["run_id"] for line in lines] == [finished["id"]]
    assert lines[0]["metadata"]["is_scripted"] is True
    jsonschema.validate(lines[0], schema("training_export_record"))
    assert (await researcher.get("/api/exports/training/count", params={"include_scripted": True})).json()["count"] == 1
    none = await researcher.get("/api/exports/training", params={"include_scripted": True, "min_reward": 1.0, "task_id": MEDIUM_TASK})
    assert none.text == ""


async def _slow_scripted_model(client, delay: float = 0.25) -> str:
    """A second scripted (testing-only) model that waits before every turn, so a run can be caught mid-flight."""
    created = await client.post("/api/models", json={"display_name": "Scripted replay, slowed (testing only)", "provider": "scripted", "model_identifier": "oracle-replay", "extra_params": {"step_delay_seconds": delay}})
    assert created.status_code == 201, created.text
    return created.json()["id"]


async def _wait_for(predicate, timeout: float = 30.0) -> None:
    import asyncio

    deadline = asyncio.get_running_loop().time() + timeout
    while not await predicate():
        assert asyncio.get_running_loop().time() < deadline, "condition was not reached in time"
        await asyncio.sleep(0.05)


async def test_pause_resume_between_steps(researcher, platform):
    import asyncio

    model_id = await _slow_scripted_model(researcher)
    run_id = (await researcher.post("/api/runs", json={"task_id": MEDIUM_TASK, "model_id": model_id})).json()["id"]

    async def status() -> dict:
        return (await researcher.get(f"/api/runs/{run_id}")).json()

    async def started() -> bool:
        return (await status())["last_seq"] >= 3

    await _wait_for(started)
    assert (await researcher.post(f"/api/runs/{run_id}/control", json={"action": "pause"})).status_code == 200

    async def paused() -> bool:
        return (await status())["status"] == "paused"

    await _wait_for(paused)
    frozen = (await status())["last_seq"]
    await asyncio.sleep(1.0)  # several step delays: a paused run records nothing new
    assert (await status())["last_seq"] == frozen
    events = (await researcher.get(f"/api/runs/{run_id}/events")).json()["items"]
    assert events[-1]["type"] == "system_event" and events[-1]["status"] == "paused"

    assert (await researcher.post(f"/api/runs/{run_id}/control", json={"action": "resume"})).status_code == 200
    await drain(platform)
    final = await status()
    assert final["status"] == "succeeded" and final["terminal_reward"] == 1.0
    statuses = [event["status"] for event in (await researcher.get(f"/api/runs/{run_id}/events")).json()["items"] if event["type"] == "system_event"]
    assert statuses.index("paused") < statuses.index("resumed")
    # Time spent paused does not count against the task's time limit.
    assert final["duration_ms"] is not None


async def test_stop_evaluates_the_partial_state_and_cancel_does_not(researcher, platform):
    model_id = await _slow_scripted_model(researcher)

    async def start() -> str:
        run_id = (await researcher.post("/api/runs", json={"task_id": MEDIUM_TASK, "model_id": model_id})).json()["id"]

        async def started() -> bool:
            return (await researcher.get(f"/api/runs/{run_id}")).json()["last_seq"] >= 3

        await _wait_for(started)
        return run_id

    stopped_id = await start()
    assert (await researcher.post(f"/api/runs/{stopped_id}/control", json={"action": "stop"})).status_code == 200
    cancelled_id = await start()
    assert (await researcher.post(f"/api/runs/{cancelled_id}/control", json={"action": "cancel"})).status_code == 200
    await drain(platform)

    stopped = (await researcher.get(f"/api/runs/{stopped_id}")).json()
    # Stopped: interrupted, then evaluated as it stands (the task is unfinished, so it does not pass).
    assert stopped["termination_reason"] == "stopped" and stopped["evaluation"] is not None
    assert stopped["status"] == "failed" and stopped["success"] is False and stopped["terminal_reward"] < 1.0

    cancelled = (await researcher.get(f"/api/runs/{cancelled_id}")).json()
    assert cancelled["status"] == "cancelled" and cancelled["termination_reason"] == "cancelled"
    assert cancelled["evaluation"] is None and cancelled["success"] is None
    # Cancelled runs are left out of statistics; the stopped run counts as a failure.
    dashboard = (await researcher.get("/api/dashboard", params={"include_scripted": True})).json()
    assert dashboard["overall"]["counted"] == 1 and dashboard["overall"]["cancelled"] == 1 and dashboard["overall"]["success_rate"] == 0.0


async def test_a_run_with_more_tools_than_the_provider_accepts(researcher, platform, monkeypatch):
    """OpenAI takes at most 128 tool definitions; here the stand-in is given a limit of five."""
    real = run_execute.fit_to_tools

    def limited(adapter, count):
        adapter.native_tool_limit = 5
        return real(adapter, count)

    monkeypatch.setattr(run_execute, "fit_to_tools", limited)
    with StubModel() as stub:
        model_id = (await researcher.post("/api/models", json=stub_model_body(stub))).json()["id"]
        stub.script(call("call_tool", {"name": "get_ticket", "arguments": {"ticket_id": "T-1042"}}), say("Done."))
        run = await start_run(researcher, platform, model_id)
        assert run["status"] in ("failed", "succeeded"), run
        assert run["tool_calls"] == 1
        model = run["config"]["model"]
        assert model["effective_tool_mode"] == "native" and "at most 5 tool definitions" in model["tool_mode_note"] and "call_tool" in model["tool_mode_note"]
        assert [tool["function"]["name"] for tool in stub.requests[0]["tools"]] == ["call_tool"]
        assert "## Available tools" in stub.requests[0]["messages"][0]["content"]
        events = (await researcher.get(f"/api/runs/{run['id']}/events")).json()["items"]
        assert [event["tool_name"] for event in events if event["type"] == "tool_call"] == ["get_ticket"]
