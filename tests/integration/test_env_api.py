"""The environment contract over HTTP (spec §3): POST /envs/{id}/reset | step | close, state isolation."""

from __future__ import annotations

from platform_fixtures import EASY_TASK


async def _oracle(client, task_id: str = EASY_TASK) -> list[dict]:
    return (await client.get(f"/api/tasks/{task_id}")).json()["definition"]["oracle_solution"]


async def _create(client, **body) -> dict:
    response = await client.post("/envs", json=body)
    assert response.status_code == 201, response.text
    return response.json()


async def test_reset_step_close_at_the_root_path(researcher):
    created = await _create(researcher, gym_id="helpdesk", seed=3)
    env_id = created["instance"]["id"]
    assert created["observation"]["kind"] == "initial"
    assert created["episode"]["step_index"] == 0 and len(created["episode"]["tools"]) == 20

    reset = await researcher.post(f"/envs/{env_id}/reset", json={"seed": 11})
    assert reset.status_code == 200 and reset.json()["episode"]["seed"] == 11

    step = await researcher.post(f"/envs/{env_id}/step", json={"tool_name": "list_tickets", "arguments": {"status": "open"}})
    assert step.status_code == 200, step.text
    result = step.json()
    assert set(result) >= {"observation", "reward", "terminated", "truncated", "info"}
    assert result["info"]["tool_status"] == "ok" and result["terminated"] is False
    assert result["info"]["state_diff"]["total_changes"] == 0  # a read-only tool changes nothing

    closed = await researcher.post(f"/envs/{env_id}/close")
    assert closed.status_code == 200 and closed.json()["closed"] is True
    after = await researcher.post(f"/envs/{env_id}/step", json={"tool_name": "list_groups", "arguments": {}})
    assert after.status_code == 409


async def test_the_api_prefix_serves_the_same_contract(researcher):
    created = (await researcher.post("/api/envs", json={"gym_id": "helpdesk"})).json()
    env_id = created["instance"]["id"]
    assert (await researcher.get(f"/api/envs/{env_id}")).json()["instance"]["id"] == env_id
    assert (await researcher.get(f"/envs/{env_id}")).json()["instance"]["id"] == env_id


async def test_tool_errors_are_results_not_http_errors(researcher):
    env_id = (await _create(researcher, gym_id="helpdesk"))["instance"]["id"]
    invalid = (await researcher.post(f"/envs/{env_id}/step", json={"tool_name": "set_ticket_priority", "arguments": {"nonsense": 1}})).json()
    assert invalid["info"]["tool_status"] == "error" and invalid["info"]["error_code"] == "VALIDATION_ERROR"
    unknown = (await researcher.post(f"/envs/{env_id}/step", json={"tool_name": "drop_all_tables", "arguments": {}})).json()
    assert unknown["info"]["tool_status"] == "error" and unknown["info"]["error_code"] == "NOT_FOUND" and "Unknown tool" in unknown["observation"]["text"]
    missing = (await researcher.post(f"/envs/{env_id}/step", json={"tool_name": "get_ticket", "arguments": {"ticket_id": "T-0"}})).json()
    assert missing["info"]["tool_status"] == "error" and missing["info"]["error_code"] == "NOT_FOUND"
    assert (await researcher.get(f"/envs/{env_id}/diff")).json()["summary"]["total_changes"] == 0


async def test_malformed_actions_are_rejected(researcher):
    env_id = (await _create(researcher, gym_id="helpdesk"))["instance"]["id"]
    response = await researcher.post(f"/envs/{env_id}/step", json={"unexpected": True})
    assert response.status_code == 422
    assert (await researcher.post("/envs/env_missing/step", json={"tool_name": "x", "arguments": {}})).status_code == 404
    assert (await researcher.post("/envs", json={"gym_id": "no_such_gym"})).status_code == 404


async def test_task_attached_episode_is_scored_on_the_final_step(researcher):
    """An external trainer can drive an episode over HTTP and receive the task's verified reward."""
    created = await _create(researcher, task_id=EASY_TASK)
    env_id = created["instance"]["id"]
    assert created["observation"]["data"]["task_prompt"]
    for action in await _oracle(researcher):
        result = (await researcher.post(f"/envs/{env_id}/step", json=action)).json()
        assert result["info"]["tool_status"] == "ok" and result["terminated"] is False
    final = (await researcher.post(f"/envs/{env_id}/step", json={"type": "final_answer", "content": "Priority raised."})).json()
    assert final["terminated"] is True and final["reward"] == 1.0
    assert final["info"]["evaluation"]["success"] is True


async def test_doing_nothing_fails_the_task(researcher):
    env_id = (await _create(researcher, task_id=EASY_TASK))["instance"]["id"]
    final = (await researcher.post(f"/envs/{env_id}/step", json={"type": "final_answer", "content": "Done."})).json()
    # Partial credit is possible (a "nothing else changed" verifier passes), but the task is not solved.
    assert final["terminated"] is True and final["reward"] < 1.0
    assert final["info"]["evaluation"]["success"] is False


async def test_instances_are_isolated_from_each_other_and_from_the_template(researcher):
    first = (await _create(researcher, gym_id="helpdesk"))["instance"]["id"]
    second = (await _create(researcher, gym_id="helpdesk"))["instance"]["id"]
    for action in await _oracle(researcher):
        assert (await researcher.post(f"/envs/{first}/step", json=action)).json()["info"]["tool_status"] == "ok"

    assert (await researcher.get(f"/envs/{first}/diff")).json()["summary"]["total_changes"] > 0
    assert (await researcher.get(f"/envs/{second}/diff")).json()["summary"]["total_changes"] == 0

    ticket = {"sql": "select priority from tickets where id = 'T-1107'"}
    template = (await researcher.post("/api/gyms/helpdesk/database/query", json=ticket)).json()["rows"]
    changed = (await researcher.get(f"/envs/{first}/state", params={"table": "tickets", "only_changed": True})).json()
    assert [row[changed["columns"].index("id")] for row in changed["rows"]] == ["T-1107"]
    assert changed["markers"][0]["op"] == "update" and "priority" in changed["markers"][0]["changed_columns"]
    untouched = (await researcher.get(f"/envs/{second}/state", params={"table": "tickets", "only_changed": True})).json()
    assert untouched["rows"] == []
    assert template == (await researcher.post("/api/gyms/helpdesk/database/query", json=ticket)).json()["rows"]


async def test_reset_restores_the_initial_state_deterministically(researcher):
    env_id = (await _create(researcher, gym_id="helpdesk", seed=5))["instance"]["id"]
    before = (await researcher.post(f"/envs/{env_id}/snapshot")).json()["snapshot_hash"]
    for action in await _oracle(researcher):
        await researcher.post(f"/envs/{env_id}/step", json=action)
    assert (await researcher.post(f"/envs/{env_id}/snapshot")).json()["snapshot_hash"] != before
    await researcher.post(f"/envs/{env_id}/reset", json={"seed": 5})
    assert (await researcher.post(f"/envs/{env_id}/snapshot")).json()["snapshot_hash"] == before


async def test_trajectory_can_be_turned_into_an_oracle_solution(researcher):
    env_id = (await _create(researcher, gym_id="helpdesk", kind="recording"))["instance"]["id"]
    oracle = await _oracle(researcher)
    for action in oracle:
        await researcher.post(f"/envs/{env_id}/step", json=action)
    await researcher.post(f"/envs/{env_id}/step", json={"tool_name": "get_ticket", "arguments": {"ticket_id": "T-0"}})  # fails
    recorded = (await researcher.get(f"/envs/{env_id}/trajectory")).json()
    assert recorded["oracle_solution"] == oracle
    assert recorded["skipped_failed_calls"] == 1 and len(recorded["steps"]) == len(oracle) + 1


async def test_snapshot_and_restore_round_trip(researcher):
    env_id = (await _create(researcher, gym_id="helpdesk"))["instance"]["id"]
    for action in await _oracle(researcher):
        await researcher.post(f"/envs/{env_id}/step", json=action)
    saved = await researcher.post(f"/envs/{env_id}/snapshots", json={"label": "after priority change"})
    assert saved.status_code == 201
    snapshot = saved.json()
    restored = await researcher.post(f"/api/snapshots/{snapshot['id']}/restore", json={"label": "restored"})
    assert restored.status_code == 201, restored.text
    new_env = restored.json()["instance"]["id"]
    assert new_env != env_id
    wanted = (await _oracle(researcher))[0]["arguments"]["priority"]
    stored = (await researcher.post(f"/api/snapshots/{snapshot['id']}/query", json={"sql": "select priority from tickets where id = 'T-1107'"})).json()["rows"]
    assert stored == [[wanted]]
    # The restored instance starts from the snapshot: reading the ticket through a tool shows the saved value.
    ticket = (await researcher.post(f"/envs/{new_env}/step", json={"tool_name": "get_ticket", "arguments": {"ticket_id": "T-1107"}})).json()
    assert ticket["observation"]["data"]["data"]["ticket"]["priority"] == wanted
    # A new episode starting from the snapshot has no changes relative to it.
    assert (await researcher.get(f"/envs/{new_env}/diff")).json()["summary"]["total_changes"] == 0


async def test_deleted_instances_are_gone(researcher):
    env_id = (await _create(researcher, gym_id="helpdesk"))["instance"]["id"]
    assert (await researcher.delete(f"/envs/{env_id}")).status_code == 200
    assert (await researcher.get(f"/envs/{env_id}")).status_code == 404
    assert env_id not in [item["id"] for item in (await researcher.get("/envs")).json()["items"]]


async def test_each_tool_is_callable_over_http(researcher):
    """The generated per-tool API: POST /envs/{id}/tools/{tool} goes through the same pipeline as step()."""
    env_id = (await _create(researcher, gym_id="helpdesk"))["instance"]["id"]
    read = (await researcher.post(f"/envs/{env_id}/tools/get_ticket", json={"ticket_id": "T-1107"})).json()
    assert read["info"]["tool_status"] == "ok" and read["observation"]["data"]["data"]["ticket"]["id"] == "T-1107"
    write = (await researcher.post(f"/api/envs/{env_id}/tools/set_ticket_priority", json={"ticket_id": "T-1107", "priority": "urgent"})).json()
    assert write["info"]["tool_status"] == "ok" and write["info"]["state_diff"]["total_changes"] == 2
    invalid = (await researcher.post(f"/envs/{env_id}/tools/set_ticket_priority", json={"ticket_id": "T-1107"})).json()
    assert invalid["info"]["error_code"] == "VALIDATION_ERROR"
    unknown = (await researcher.post(f"/envs/{env_id}/tools/drop_everything", json={})).json()
    assert unknown["info"]["error_code"] == "NOT_FOUND"
    assert len((await researcher.get(f"/envs/{env_id}/trajectory")).json()["steps"]) == 4


async def test_ready_made_arguments_work_and_change_nothing(researcher, viewer):
    env_id = (await _create(researcher, gym_id="helpdesk"))["instance"]["id"]
    for tool in ("get_ticket", "set_ticket_priority", "create_ticket"):
        samples = (await viewer.get(f"/api/envs/{env_id}/tools/{tool}/samples")).json()
        first = samples["samples"][0]
        assert samples["tool_name"] == tool and first["works"] is True and first["arguments"]
        assert (await researcher.get(f"/envs/{env_id}/trajectory")).json()["steps"] == []
        assert (await researcher.get(f"/envs/{env_id}/diff")).json()["summary"]["total_changes"] == 0
    executed = (await researcher.post(f"/envs/{env_id}/tools/{tool}", json=first["arguments"])).json()
    assert executed["info"]["tool_status"] == "ok" and executed["info"]["state_diff"]["total_changes"] > 0
    assert (await researcher.get(f"/envs/{env_id}/tools/no_such_tool/samples")).status_code == 404
    assert (await researcher.get("/envs/env_missing/tools/get_ticket/samples")).status_code == 404


async def test_the_tool_catalogue_shows_samples_from_a_seed_database(viewer, anon):
    samples = (await viewer.get("/api/gyms/helpdesk/tools/get_ticket/samples")).json()
    assert samples["samples"][0]["arguments"]["ticket_id"] and samples["samples"][0]["works"] is None
    assert samples["seed_id"] == (await viewer.get("/api/gyms/helpdesk/seeds")).json()["default_seed_id"]
    assert (await viewer.get("/api/gyms/helpdesk/tools/get_ticket/samples", params={"seed_id": "nope"})).status_code == 404
    assert (await viewer.get("/api/gyms/helpdesk/tools/nope/samples")).status_code == 404
    assert (await anon.get("/api/gyms/helpdesk/tools/get_ticket/samples")).status_code == 401
