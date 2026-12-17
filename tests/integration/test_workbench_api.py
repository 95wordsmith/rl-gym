"""The task workbench: solve a task on a private copy, prove its verifiers, then save it (D-68)."""

from __future__ import annotations

from typing import Any

import httpx
from platform_fixtures import EASY_TASK, MEDIUM_TASK
from rlgym_platform.context import PlatformContext
from rlgym_platform.db_mgmt.maintenance import cleanup_expired


async def _definition(client: httpx.AsyncClient, task_id: str) -> dict[str, Any]:
    return (await client.get(f"/api/tasks/{task_id}")).json()["definition"]


def _by_id(trial: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {entry["id"]: entry for entry in trial["results"]}


async def test_solving_a_half_written_task_by_hand(researcher: httpx.AsyncClient):
    # Only the gym is chosen: no name, no prompt, a verifier nobody finished.
    draft: dict[str, Any] = {"name": "", "user_prompt": "", "gym": {"id": "helpdesk"}, "verifiers": [{"id": "later", "type": "sql"}]}
    opened = await researcher.post("/api/tasks/workbench", json={"definition": draft})
    assert opened.status_code == 200, opened.text
    bench = opened.json()
    copy_id = bench["instance"]["id"]
    assert bench["instance"]["kind"] == "workbench"
    assert bench["episode"]["step_index"] == 0 and "set_ticket_priority" in bench["episode"]["tools"]

    # It is not one of the Tool Explorer's instances, but it works like one.
    assert copy_id not in {item["id"] for item in (await researcher.get("/api/envs")).json()["items"]}
    call = {"tool_name": "set_ticket_priority", "arguments": {"ticket_id": "T-1042", "priority": "high"}}
    step = (await researcher.post(f"/api/envs/{copy_id}/step", json={"action": call})).json()
    assert step["info"]["tool_status"] == "ok"
    assert (await researcher.get(f"/api/envs/{copy_id}/diff")).json()["summary"]["total_changes"] >= 1

    # Starting again with the recorded solution: the same copy, the untouched database, then the solution.
    draft["oracle_solution"] = [call]
    again = (await researcher.post("/api/tasks/workbench", json={"definition": draft, "instance_id": copy_id})).json()
    assert again["instance"]["id"] == copy_id
    assert again["solution"]["completed"] and [entry["status"] for entry in again["solution"]["steps"]] == ["ok"]
    assert again["changes"]["total_changes"] >= 1
    plain = (await researcher.post("/api/tasks/workbench", json={"definition": draft, "instance_id": copy_id, "with_solution": False})).json()
    assert plain["changes"]["total_changes"] == 0 and plain["solution"]["steps"] == []


async def test_a_failing_step_is_named_and_the_rest_is_not_run(researcher: httpx.AsyncClient):
    draft = {
        "gym": {"id": "helpdesk"},
        "oracle_solution": [
            {"tool_name": "get_ticket", "arguments": {"ticket_id": "T-1042"}},
            {"tool_name": "get_ticket", "arguments": {"ticket_id": "T-0"}},
            {"tool_name": "get_ticket", "arguments": {"ticket_id": "${steps.0.data.id}"}},
        ],
    }
    solution = (await researcher.post("/api/tasks/workbench", json={"definition": draft})).json()["solution"]
    assert not solution["completed"] and solution["failed_step"] == 1
    assert [entry["status"] for entry in solution["steps"]] == ["ok", "error", "not_run"]
    assert solution["steps"][1]["error_code"] and solution["steps"][1]["message"]

    draft["oracle_solution"] = [{"tool_name": "get_ticket", "arguments": {"ticket_id": "${steps.4.data.id}"}}]
    solution = (await researcher.post("/api/tasks/workbench", json={"definition": draft})).json()["solution"]
    assert solution["steps"][0]["error_code"] == "REFERENCE" and "has not run yet" in solution["steps"][0]["message"]


async def test_the_copy_follows_the_tasks_own_settings(researcher: httpx.AsyncClient):
    draft = {
        "gym": {"id": "helpdesk"},
        "tool_policy": {"allow_writes": False, "denied_tools": ["search_tickets"]},
        "episode": {"seed": 7, "initial_time": "2031-05-01T08:00:00Z"},
        # Limits belong to the agent: a person trying things out is not stopped by them.
        "limits": {"max_steps": 1, "max_tool_calls": 1, "max_seconds": 300, "max_tokens": 1000},
    }
    bench = (await researcher.post("/api/tasks/workbench", json={"definition": draft})).json()
    assert bench["episode"]["seed"] == 7 and bench["episode"]["current_time"].startswith("2031-05-01T08:00:00")
    assert "search_tickets" not in bench["episode"]["tools"]
    url = f"/api/envs/{bench['instance']['id']}/step"
    for _ in range(3):
        read = (await researcher.post(url, json={"action": {"tool_name": "get_ticket", "arguments": {"ticket_id": "T-1042"}}})).json()
        assert read["info"]["tool_status"] == "ok" and not read["truncated"]
    write = (await researcher.post(url, json={"action": {"tool_name": "set_ticket_priority", "arguments": {"ticket_id": "T-1042", "priority": "high"}}})).json()
    assert write["info"]["error_code"] == "WRITE_DISABLED"


async def test_verifiers_are_tried_before_and_after_the_solution(researcher: httpx.AsyncClient):
    definition = await _definition(researcher, MEDIUM_TASK)
    trial = (await researcher.post("/api/tasks/workbench/verifiers", json={"definition": definition})).json()
    assert trial["against"] == "golden_solution" and trial["solution"]["completed"]
    results = _by_id(trial)
    assert "works" in {entry["verdict"] for entry in results.values()}
    assert results["no_collateral_damage"]["verdict"] == "guard"
    assert not {"error", "fails", "inverted", "invalid"} & {entry["verdict"] for entry in results.values()}
    assert trial["task"]["before"]["success"] is False
    assert trial["task"]["after"] == {"success": True, "terminal_reward": 1.0}

    # One of them alone, as the button on a verifier does.
    one = next(entry["id"] for entry in trial["results"] if entry["verdict"] == "works")
    single = (await researcher.post("/api/tasks/workbench/verifiers", json={"definition": definition, "verifier_ids": [one]})).json()
    assert [entry["id"] for entry in single["results"]] == [one] and single["task"] is None
    assert single["results"][0]["before"]["passed"] is False and single["results"][0]["after"]["passed"] is True
    assert (await researcher.post("/api/tasks/workbench/verifiers", json={"definition": definition, "verifier_ids": ["nope"]})).status_code == 404


async def test_each_kind_of_wrong_verifier_is_recognised(researcher: httpx.AsyncClient):
    definition = await _definition(researcher, EASY_TASK)
    count = "SELECT COUNT(*) AS n FROM tickets"

    def sql(name: str, query: str, value: Any) -> dict[str, Any]:
        return {"id": name, "type": "sql", "query": query, "expect": {"values": {"n": value}}}

    definition["verifiers"] = [
        sql("always", count, {"gte": 1}),
        sql("never", count, -1),
        sql("typo", "SELECT COUNT(*) AS n FROM tickts", 1),
        sql("writes", "DELETE FROM tickets", 1),
        {"id": "unfinished", "type": "sql", "query": count},
        sql("always", count, 1),
        {"id": "nothing_changed", "type": "state_diff", "allowed_changes": []},
        {"id": "opinion", "type": "llm_judge", "rubric": "Was it polite?", "required": False},
        {"id": "no_deletion", "type": "tool_output", "tool_name": "delete_ticket", "called": False},
    ]
    trial = (await researcher.post("/api/tasks/workbench/verifiers", json={"definition": definition})).json()
    verdicts = [(entry["id"], entry["verdict"]) for entry in trial["results"]]
    assert verdicts == [
        ("always", "always_passes"),
        ("never", "fails"),
        ("typo", "error"),
        ("writes", "invalid"),
        ("unfinished", "invalid"),
        ("always", "invalid"),
        ("nothing_changed", "inverted"),
        ("opinion", "not_run"),
        ("no_deletion", "guard"),
    ], verdicts
    by_index = {entry["index"]: entry for entry in trial["results"]}
    assert "tickts" in by_index[2]["after"]["error"]
    assert "expect" in by_index[4]["advice"] and "id" in by_index[5]["advice"]
    # With verifiers that cannot run there is no verdict on the whole task.
    assert trial["task"] is None


async def test_verifiers_on_the_working_copy_catch_a_deliberate_mistake(researcher: httpx.AsyncClient):
    definition = await _definition(researcher, EASY_TASK)
    copy_id = (await researcher.post("/api/tasks/workbench", json={"definition": definition})).json()["instance"]["id"]
    body = {"definition": definition, "instance_id": copy_id}
    good = (await researcher.post("/api/tasks/workbench/verifiers", json=body)).json()
    assert good["against"] == "working_copy" and good["task"]["now"]["success"] is True
    assert {entry["verdict"] for entry in good["results"]} == {"passes"}

    wrong = {"tool_name": "set_ticket_priority", "arguments": {"ticket_id": "T-1042", "priority": "urgent"}}
    assert (await researcher.post(f"/api/envs/{copy_id}/step", json={"action": wrong})).json()["info"]["tool_status"] == "ok"
    bad = (await researcher.post("/api/tasks/workbench/verifiers", json=body)).json()
    assert bad["task"]["now"]["success"] is False
    assert _by_id(bad)["no_collateral_damage"]["verdict"] == "fails"


async def test_without_a_solution_only_the_untouched_database_is_looked_at(researcher: httpx.AsyncClient):
    definition = await _definition(researcher, EASY_TASK)
    definition["oracle_solution"] = None
    trial = (await researcher.post("/api/tasks/workbench/verifiers", json={"definition": definition})).json()
    assert {entry["verdict"] for entry in trial["results"]} == {"no_solution"}
    assert all(entry["after"] is None and entry["before"] is not None for entry in trial["results"])
    refused = await researcher.post("/api/tasks/workbench/suggestion", json={"definition": definition})
    assert refused.status_code == 422 and "golden solution" in refused.json()["error"]["message"]


async def test_suggested_verifiers_prove_the_task(researcher: httpx.AsyncClient):
    """What is read off the solution's changes is itself a valid set of verifiers, for tasks of different kinds."""
    for task_id in (EASY_TASK, MEDIUM_TASK):
        definition = await _definition(researcher, task_id)
        suggestion = (await researcher.post("/api/tasks/workbench/suggestion", json={"definition": definition})).json()
        assert [item["id"] for item in suggestion["verifiers"]] == ["expected_changes", "no_collateral_damage"]
        definition["verifiers"] = suggestion["verifiers"]
        trial = (await researcher.post("/api/tasks/workbench/verifiers", json={"definition": definition})).json()
        assert {key: entry["verdict"] for key, entry in _by_id(trial).items()} == {"expected_changes": "works", "no_collateral_damage": "guard"}
        report = (await researcher.post("/api/tasks/workbench/check", json={"definition": definition})).json()
        assert report["valid"], report["checks"]


async def test_a_solution_that_changes_nothing_is_recognised_by_its_lookups(researcher: httpx.AsyncClient):
    draft = {"gym": {"id": "helpdesk"}, "oracle_solution": [{"tool_name": "get_ticket", "arguments": {"ticket_id": "T-1042"}}]}
    draft["verifiers"] = (await researcher.post("/api/tasks/workbench/suggestion", json={"definition": draft})).json()["verifiers"]
    trial = (await researcher.post("/api/tasks/workbench/verifiers", json={"definition": draft})).json()
    assert {key: entry["verdict"] for key, entry in _by_id(trial).items()} == {"answer_looked_up": "works", "no_collateral_damage": "guard"}
    assert trial["task"]["after"]["success"] is True


async def test_checking_an_unsaved_task_saves_nothing(researcher: httpx.AsyncClient):
    definition = await _definition(researcher, EASY_TASK)
    definition.pop("id")
    before = (await researcher.get("/api/tasks")).json()["total"]
    report = (await researcher.post("/api/tasks/workbench/check", json={"definition": definition})).json()
    assert report["valid"] and {check["id"]: check["status"] for check in report["checks"]}["deterministic"] == "pass"
    definition["verifiers"] = []
    assert not (await researcher.post("/api/tasks/workbench/check", json={"definition": definition})).json()["valid"]
    definition["user_prompt"] = ""
    incomplete = await researcher.post("/api/tasks/workbench/check", json={"definition": definition})
    assert incomplete.status_code == 422 and incomplete.json()["error"]["details"]["errors"][0]["path"] == "user_prompt"
    assert (await researcher.get("/api/tasks")).json()["total"] == before


async def test_copies_are_private_few_and_rebuilt_when_they_are_gone(researcher: httpx.AsyncClient, admin: httpx.AsyncClient, viewer: httpx.AsyncClient, platform: PlatformContext):
    draft = {"gym": {"id": "helpdesk"}}
    first = (await researcher.post("/api/tasks/workbench", json={"definition": draft})).json()["instance"]["id"]
    # Somebody else's copy is never started again under their hands: they get their own.
    other = (await admin.post("/api/tasks/workbench", json={"definition": draft, "instance_id": first})).json()["instance"]["id"]
    assert other != first
    assert (await viewer.post("/api/tasks/workbench", json={"definition": draft})).status_code == 403

    copies = [first] + [(await researcher.post("/api/tasks/workbench", json={"definition": draft})).json()["instance"]["id"] for _ in range(5)]
    kept = [copy_id for copy_id in copies if (await researcher.get(f"/api/envs/{copy_id}")).status_code == 200]
    assert kept == copies[1:]  # the oldest one made room
    assert (await admin.get(f"/api/envs/{other}")).status_code == 200

    # The nightly clean-up removed it: the next start makes a new one instead of failing.
    await cleanup_expired(platform, explorer_ttl_hours=0)
    assert (await researcher.get(f"/api/envs/{copies[-1]}")).status_code == 404
    renewed = await researcher.post("/api/tasks/workbench", json={"definition": draft, "instance_id": copies[-1]})
    assert renewed.status_code == 200 and renewed.json()["instance"]["id"] != copies[-1]


async def test_a_runs_database_is_not_a_workbench(researcher: httpx.AsyncClient, platform: PlatformContext):
    definition = await _definition(researcher, EASY_TASK)
    models = (await researcher.get("/api/models")).json()["items"]
    scripted = next(model["id"] for model in models if model["provider"] == "scripted")
    run = (await researcher.post("/api/runs", json={"task_id": EASY_TASK, "model_id": scripted})).json()
    await platform.queue.join(timeout=60)
    env_id = next(item["id"] for item in (await researcher.get("/api/envs", params={"include_runs": True})).json()["items"] if item["run_id"] == run["id"])
    refused = await researcher.post("/api/tasks/workbench/verifiers", json={"definition": definition, "instance_id": env_id})
    assert refused.status_code == 409
