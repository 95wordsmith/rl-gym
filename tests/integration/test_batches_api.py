"""Rollouts (spec §11): batches of task × model × repeat, consistency metrics, exports, dashboard and analytics.

Uses the scripted oracle-replay provider (testing only). A task with a deliberately useless oracle gives the
batch a failing column, so the metrics are checked on mixed results rather than on all-success data.
"""

from __future__ import annotations

import csv
import io
import json

import jsonschema
from platform_fixtures import EASY_TASK, MEDIUM_TASK, REPO_ROOT, drain, parse_sse
from rlgym_platform.rollouts import service as rollout_service


async def second_scripted_model(client) -> str:
    response = await client.post("/api/models", json={"display_name": "Scripted replay B (testing only)", "provider": "scripted", "model_identifier": "oracle-replay"})
    assert response.status_code == 201, response.text
    assert response.json()["is_scripted"] is True
    return response.json()["id"]


async def failing_task(client) -> str:
    """A copy of the easy task whose scripted 'solution' only reads, so every run of it fails verification."""
    definition = (await client.get(f"/api/tasks/{EASY_TASK}")).json()["definition"]
    definition.pop("id")
    definition.pop("validation_status", None)
    definition.update(name="Raise priority (oracle does nothing)", benchmark=None, oracle_solution=[{"tool_name": "get_ticket", "arguments": {"ticket_id": "T-1107"}}])
    created = await client.post("/api/tasks", json={"definition": definition})
    assert created.status_code == 201, created.text
    assert created.json()["validation_status"] != "validated"
    return created.json()["id"]


async def run_batch(client, platform, **body) -> dict:
    created = await client.post("/api/batches", json=body)
    assert created.status_code == 201, created.text
    await drain(platform, timeout=300)
    return created.json()


async def test_two_tasks_three_repeats_two_models(researcher, platform, scripted_model_id):
    other_model = await second_scripted_model(researcher)
    batch = await run_batch(researcher, platform, name="consistency check", task_ids=[EASY_TASK, MEDIUM_TASK], model_ids=[scripted_model_id, other_model], repeats=3, concurrency=4)
    assert batch["total_runs"] == 12

    results = (await researcher.get(f"/api/batches/{batch['id']}/results")).json()
    assert results["batch"]["status"] == "completed" and results["batch"]["completed_runs"] == 12
    assert results["batch"]["includes_scripted"] is True and results["partial"] is False
    assert results["overall"]["counted"] == 12 and results["overall"]["success_rate"] == 1.0

    consistency = results["consistency"]
    assert consistency["max_k"] == 3
    assert [(point["k"], point["value"]) for point in consistency["pass_at_k"]] == [(1, 1.0), (2, 1.0), (3, 1.0)]
    assert [(point["k"], point["value"]) for point in consistency["pass_hat_k"]] == [(1, 1.0), (2, 1.0), (3, 1.0)]
    assert {row["model_id"] for row in results["by_model"]} == {scripted_model_id, other_model}
    assert all(row["counted"] == 6 and row["is_scripted"] for row in results["by_model"])
    assert {row["task_id"]: row["counted"] for row in results["by_task"]} == {EASY_TASK: 6, MEDIUM_TASK: 6}
    assert len(results["matrix"]) == 4 and all(len(cell["run_ids"]) == 3 for cell in results["matrix"])

    runs = (await researcher.get("/api/runs", params={"batch_id": batch["id"], "page_size": 200})).json()["items"]
    assert len(runs) == 12 and all(run["batch_id"] == batch["id"] for run in runs)
    seeds: dict[tuple[str, str], list[int]] = {}
    for run in runs:
        seeds.setdefault((run["task_id"], run["model_id"]), []).append(run["seed"])
    for values in seeds.values():
        ordered = sorted(values)
        assert ordered == [ordered[0], ordered[0] + 1, ordered[0] + 2]  # seed_mode=increment: one seed per repeat


async def test_mixed_results_give_the_expected_metrics(researcher, platform, scripted_model_id):
    bad_task = await failing_task(researcher)
    batch = await run_batch(researcher, platform, task_ids=[EASY_TASK, bad_task], model_ids=[scripted_model_id], repeats=3, allow_unvalidated=True)
    results = (await researcher.get(f"/api/batches/{batch['id']}/results")).json()
    assert results["batch"]["config"]["unvalidated_task_ids"] == [bad_task]

    overall = results["overall"]
    assert (overall["counted"], overall["succeeded"], overall["not_successful"], overall["errors"]) == (6, 3, 3, 0)
    assert overall["success_rate"] == 0.5
    by_task = {row["task_id"]: row for row in results["by_task"]}
    assert by_task[EASY_TASK]["success_rate"] == 1.0 and by_task[bad_task]["success_rate"] == 0.0
    assert by_task[bad_task]["mean_reward"] < 1.0
    # One task always passes and one never does: pass@k and pass^k both average to 0.5 for every k.
    assert [point["value"] for point in results["consistency"]["pass_at_k"]] == [0.5, 0.5, 0.5]
    assert [point["value"] for point in results["consistency"]["pass_hat_k"]] == [0.5, 0.5, 0.5]
    failures = results["verifier_failures"]  # every verifier, most-failed first
    failed = [row for row in failures if row["failed"]]
    assert failed and failures[: len(failed)] == failed
    assert all(row["task_id"] == bad_task and row["evaluated"] == 3 and row["failed"] == 3 and row["failure_rate"] == 1.0 for row in failed)
    assert all(row["failed"] == 0 and row["failure_rate"] == 0.0 for row in failures if row["task_id"] == EASY_TASK)

    failed_runs = (await researcher.get("/api/runs", params={"batch_id": batch["id"], "success": False})).json()
    assert failed_runs["total"] == 3 and all(run["status"] == "failed" and run["task_id"] == bad_task for run in failed_runs["items"])


async def test_batch_exports(researcher, platform, scripted_model_id):
    batch = await run_batch(researcher, platform, task_ids=[EASY_TASK, MEDIUM_TASK], model_ids=[scripted_model_id], repeats=2)

    exported = await researcher.get(f"/api/batches/{batch['id']}/export", params={"format": "csv"})
    assert exported.status_code == 200 and exported.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(exported.text)))
    assert len(rows) == 4 and {row["task_id"] for row in rows} == {EASY_TASK, MEDIUM_TASK}
    assert all(row["status"] == "succeeded" and row["is_scripted"] in ("True", "true") for row in rows)

    as_json = (await researcher.get(f"/api/batches/{batch['id']}/export", params={"format": "json"})).json()
    assert len(as_json["runs"]) == 4 and as_json["runs"][0]["terminal_reward"] == 1.0

    jsonl = await researcher.get(f"/api/batches/{batch['id']}/export", params={"format": "jsonl", "training_format": "anthropic"})
    lines = [json.loads(line) for line in jsonl.text.splitlines()]
    assert len(lines) == 4
    schema = json.loads((REPO_ROOT / "schemas" / "training_export_record.schema.json").read_text(encoding="utf-8"))
    for line in lines:
        jsonschema.validate(line, schema)
        assert line["metadata"]["format"] == "anthropic" and line["rewards"]["success"] is True


async def test_batch_progress_stream(researcher, platform, scripted_model_id):
    batch = await run_batch(researcher, platform, task_ids=[EASY_TASK], model_ids=[scripted_model_id], repeats=2)
    events = parse_sse((await researcher.get(f"/api/batches/{batch['id']}/stream")).text)
    assert [event["event"] for event in events] == ["progress", "end"]
    assert events[0]["data"]["completed_runs"] == 2 and events[0]["data"]["progress"] == 1.0
    assert events[1]["data"]["reason"] == "completed"


async def test_benchmarks_only_run_validated_tasks(researcher, platform, scripted_model_id):
    benchmarks = (await researcher.get("/api/benchmarks")).json()["items"]
    helpdesk = next(item for item in benchmarks if item["name"] == "helpdesk-v1")
    assert len(helpdesk["task_ids"]) == 10 and helpdesk["validated"] == 10

    # A copy of a benchmark task is not part of that benchmark, and it starts unvalidated.
    copy = (await researcher.post(f"/api/tasks/{EASY_TASK}/duplicate", json={"name": "Team regression: raise priority"})).json()
    assert copy["benchmark"] is None and copy["validation_status"] == "draft" and copy["source"] == "user"
    definition = {**copy["definition"], "benchmark": "team-regression"}
    saved = await researcher.put(f"/api/tasks/{copy['id']}", json={"definition": definition})
    assert saved.status_code == 200, saved.text

    refused = await researcher.post("/api/batches", json={"benchmark": "team-regression", "model_ids": [scripted_model_id]})
    assert refused.status_code == 409 and refused.json()["error"]["details"]["task_ids"] == [copy["id"]]
    # Benchmarks cannot opt out of validation.
    also_refused = await researcher.post("/api/batches", json={"benchmark": "team-regression", "model_ids": [scripted_model_id], "allow_unvalidated": True})
    assert also_refused.status_code == 409

    assert (await researcher.post(f"/api/tasks/{copy['id']}/validate")).status_code == 202
    await drain(platform)
    validated = (await researcher.get(f"/api/tasks/{copy['id']}")).json()
    assert validated["validation_status"] == "validated" and validated["validation_report"]["valid"] is True
    accepted = await researcher.post("/api/batches", json={"benchmark": "team-regression", "model_ids": [scripted_model_id], "repeats": 2})
    assert accepted.status_code == 201 and accepted.json()["total_runs"] == 2
    await drain(platform, timeout=300)
    assert (await researcher.get(f"/api/batches/{accepted.json()['id']}/results")).json()["overall"]["success_rate"] == 1.0

    # Editing the task makes its validation stale: the benchmark is refused again until it is re-validated.
    definition = {**validated["definition"], "user_prompt": validated["definition"]["user_prompt"] + " Please be quick."}
    edited = await researcher.put(f"/api/tasks/{copy['id']}", json={"definition": definition})
    assert edited.status_code == 200 and edited.json()["validation_status"] != "validated"
    assert (await researcher.post("/api/batches", json={"benchmark": "team-regression", "model_ids": [scripted_model_id]})).status_code == 409

    # Built-in oracle tasks are read-only, so the shipped benchmark cannot be changed from the UI.
    builtin = (await researcher.get(f"/api/tasks/{EASY_TASK}")).json()
    assert (await researcher.put(f"/api/tasks/{EASY_TASK}", json={"definition": builtin["definition"]})).status_code == 409
    assert (await researcher.delete(f"/api/tasks/{EASY_TASK}")).status_code == 409


async def test_batch_requests_are_validated(researcher, scripted_model_id):
    for body in (
        {"model_ids": [scripted_model_id]},  # neither tasks nor a benchmark
        {"task_ids": [EASY_TASK], "model_ids": []},
        {"task_ids": [EASY_TASK], "model_ids": [scripted_model_id], "repeats": 0},
        {"task_ids": [EASY_TASK], "model_ids": [scripted_model_id], "repeats": 51},
        {"task_ids": [EASY_TASK], "model_ids": [scripted_model_id], "seed_mode": "random"},
    ):
        assert (await researcher.post("/api/batches", json=body)).status_code == 422, body
    assert (await researcher.post("/api/batches", json={"task_ids": ["missing"], "model_ids": [scripted_model_id]})).status_code == 404
    assert (await researcher.post("/api/batches", json={"benchmark": "no-such-benchmark", "model_ids": [scripted_model_id]})).status_code == 422


async def test_cancelling_a_batch_keeps_finished_results(researcher, platform, scripted_model_id):
    async with platform.session() as session:
        batch = await rollout_service.create_batch(platform, session, None, task_ids=[EASY_TASK, MEDIUM_TASK], model_ids=[scripted_model_id], repeats=2)
        batch_id = batch.id
    # Not handed to a worker yet: every run is still queued.
    cancelled = await researcher.post(f"/api/batches/{batch_id}/cancel")
    assert cancelled.status_code == 200 and cancelled.json()["status_counts"] == {"cancelled": 4}
    await platform.queue.enqueue("execute_batch", batch_id)
    await drain(platform)
    results = (await researcher.get(f"/api/batches/{batch_id}/results")).json()
    assert results["batch"]["status"] == "cancelled"
    # Cancelled runs are not counted: no success rate is invented for a batch with no finished run.
    assert results["overall"]["counted"] == 0 and results["overall"]["success_rate"] is None
    assert (await researcher.post(f"/api/batches/{batch_id}/cancel")).status_code == 409


async def test_dashboard_and_analytics_hide_scripted_runs_unless_asked(researcher, admin, platform, scripted_model_id):
    await run_batch(researcher, platform, task_ids=[EASY_TASK, MEDIUM_TASK], model_ids=[scripted_model_id], repeats=2)

    default = (await researcher.get("/api/dashboard")).json()
    assert default["include_scripted"] is False
    assert default["totals"]["runs"] == 0 and default["totals"]["scripted_runs_hidden"] == 4
    assert default["overall"]["counted"] == 0 and default["overall"]["success_rate"] is None  # nothing is made up
    assert default["totals"]["gyms"] == 1 and default["totals"]["tasks"] == 10 and default["totals"]["tools"] == 20

    shown = (await researcher.get("/api/dashboard", params={"include_scripted": True})).json()
    assert shown["totals"]["runs"] == 4 and shown["overall"]["success_rate"] == 1.0
    assert len(shown["recent_runs"]) == 4 and all(run["is_scripted"] for run in shown["recent_runs"])

    analytics = (await researcher.get("/api/analytics", params={"include_scripted": True})).json()
    assert analytics["overall"]["counted"] == 4
    assert {row["difficulty"]: row["counted"] for row in analytics["by_difficulty"]} == {"easy": 2, "medium": 2}
    tools = {tool["tool_name"]: tool for tool in analytics["tool_usage"]["tools"]}
    assert tools["set_ticket_priority"]["calls"] == 2 and tools["set_ticket_priority"]["errors"] == 0
    assert (await researcher.get("/api/analytics")).json()["overall"]["counted"] == 0
    filtered = (await researcher.get("/api/analytics", params={"include_scripted": True, "difficulty": "easy"})).json()
    assert filtered["overall"]["counted"] == 2

    exported = await researcher.get("/api/analytics/export", params={"section": "by_task", "format": "csv", "include_scripted": True})
    rows = list(csv.DictReader(io.StringIO(exported.text)))
    assert {row["task_id"] for row in rows} == {EASY_TASK, MEDIUM_TASK} and all(row["success_rate"] == "1.0" for row in rows)
    assert (await researcher.get("/api/analytics/export", params={"section": "nonsense"})).status_code == 422

    # The default can be changed in Settings by an administrator.
    assert (await admin.patch("/api/settings", json={"include_scripted_by_default": True})).status_code == 200
    assert (await researcher.get("/api/dashboard")).json()["totals"]["runs"] == 4
