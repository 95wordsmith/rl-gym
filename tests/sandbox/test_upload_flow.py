"""Gym registration end to end (spec §17 / Phase 9): upload → tools → validate → activate → run.

The uploaded package is *untrusted*: its tools, seed, init hook and Python verifier execute only inside
sandbox containers. These tests use the real sandbox (local Docker transport); nothing is mocked.
"""

from __future__ import annotations

import io
import zipfile

from conftest import EXAMPLE_GYM, zip_directory
from platform_fixtures import drain, sql_dump
from stub_model import StubModel, call, say, stub_model_body

GYM = "todo_list"
VERSION = "1.0.0"
PYTHON_VERIFIER_TASK = "Hand over the work of a colleague who left"


async def upload(client, data: bytes, **form) -> object:
    return await client.post("/api/gyms/upload", files={"file": ("package.zip", data, "application/zip")}, data=form)


async def test_upload_validate_activate_and_run(researcher, admin, platform, example_zip, scripted_model_id):
    # ---- step 1-2: upload. Nothing from the package has been executed yet.
    uploaded = await upload(researcher, example_zip, description="Uploaded by the test-suite")
    assert uploaded.status_code == 201, uploaded.text
    assert uploaded.json()["gym_id"] == GYM and uploaded.json()["tools"] == 7
    version = (await researcher.get(f"/api/gyms/{GYM}/versions/{VERSION}")).json()
    assert version["status"] == "uploaded" and version["trusted"] is False
    assert GYM not in [gym["id"] for gym in (await researcher.get("/api/gyms")).json()["items"] if gym.get("active_version")]

    # ---- step 3: tools are discovered by importing the package inside the sandbox.
    tools = (await researcher.get(f"/api/gyms/{GYM}/versions/{VERSION}/tools")).json()
    assert tools["discovery"]["available"] is True, tools["discovery"]
    assert {tool["name"]: tool["implementation"] for tool in tools["tools"]} == dict.fromkeys(
        ["list_lists", "search_users", "search_tasks", "get_task", "create_task", "update_task_status", "assign_task"], "found"
    )

    # ---- an unvalidated version cannot be activated, and researchers cannot activate at all.
    assert (await admin.post(f"/api/gyms/{GYM}/versions/{VERSION}/activate")).status_code == 409
    assert (await researcher.post(f"/api/gyms/{GYM}/versions/{VERSION}/activate")).status_code == 403

    # ---- step 5: validation runs in the sandbox (schema, seed, tool cases, oracle tasks incl. the Python verifier).
    queued = await researcher.post(f"/api/gyms/{GYM}/versions/{VERSION}/validate")
    assert queued.status_code == 202, queued.text
    await drain(platform, timeout=600)
    version = (await researcher.get(f"/api/gyms/{GYM}/versions/{VERSION}")).json()
    report = version["validation_report"]
    assert version["status"] == "validated", [check for check in report["checks"] if check["status"] not in ("pass", "warning")]
    by_id = {check["id"]: check for check in report["checks"]}
    assert by_id["tool_cases"]["status"] == "pass" and by_id["oracle_tasks"]["status"] == "pass"
    assert report["stats"]["tool_cases"] == 39 and report["stats"]["oracle_tasks"] == 3

    # ---- activation (admin): the gym and its oracle tasks become available.
    activated = await admin.post(f"/api/gyms/{GYM}/versions/{VERSION}/activate")
    assert activated.status_code == 200, activated.text
    await drain(platform, timeout=600)
    gym = (await researcher.get(f"/api/gyms/{GYM}")).json()
    assert gym["trusted"] is False and len(gym["tools"]) == 7
    tasks = (await researcher.get("/api/tasks", params={"gym_id": GYM})).json()["items"]
    assert len(tasks) == 3 and {task["validation_status"] for task in tasks} == {"validated"}

    # ---- the database browser works on the template that was built in the sandbox.
    table = (await researcher.get(f"/api/gyms/{GYM}/database/tables/tasks", params={"page_size": 5})).json()
    assert table["total"] == 158

    # ---- a run on the uploaded gym: every tool call and the Python verifier execute in containers.
    task = next(task for task in tasks if task["name"] == PYTHON_VERIFIER_TASK)
    created = await researcher.post("/api/runs", json={"task_id": task["id"], "model_id": scripted_model_id})
    assert created.status_code == 201, created.text
    await drain(platform, timeout=600)
    run = (await researcher.get(f"/api/runs/{created.json()['id']}")).json()
    assert run["status"] == "succeeded" and run["terminal_reward"] == 1.0, run.get("error") or run["evaluation"]
    results = {result["id"]: result for result in run["evaluation"]["verifier_results"]}
    assert results["nothing_left_with_former_members"]["type"] == "python" and results["nothing_left_with_former_members"]["passed"] is True
    diff = (await researcher.get(f"/api/runs/{run['id']}/diff")).json()
    assert set(diff["summary"]["tables"]) == {"tasks", "task_events"}

    # ---- the task form with an uploaded gym. Its ready-made arguments come without a trial, because a container
    # cannot undo a call; the working copy and the trials of the verifiers run in containers.
    samples = (await researcher.get(f"/api/gyms/{GYM}/tools/update_task_status/samples")).json()["samples"]
    assert samples and all(sample["works"] is None and set(sample["arguments"]) >= {"task_id", "status"} for sample in samples)
    definition = (await researcher.get(f"/api/tasks/{task['id']}")).json()["definition"]
    bench = await researcher.post("/api/tasks/workbench", json={"definition": definition})
    assert bench.status_code == 200, bench.text
    assert bench.json()["solution"]["completed"] is True and bench.json()["changes"]["tables"]
    in_the_copy = await researcher.get(f"/api/envs/{bench.json()['instance']['id']}/tools/get_task/samples")
    assert in_the_copy.status_code == 200 and in_the_copy.json()["samples"][0]["arguments"]["task_id"], in_the_copy.text
    trial = await researcher.post("/api/tasks/workbench/verifiers", json={"definition": definition})
    assert trial.status_code == 200, trial.text
    verdicts = {entry["id"]: entry["verdict"] for entry in trial.json()["results"]}
    assert verdicts["nothing_left_with_former_members"] == "works" and set(verdicts.values()) <= {"works", "guard"}, trial.json()["results"]

    # ---- a chat and a review of one of its tasks.
    with StubModel() as stub:
        model = (await researcher.post("/api/models", json=stub_model_body(stub))).json()
        stub.script(call("get_task", {"task_id": samples[0]["arguments"]["task_id"]}), say("That is the task."))
        chat = await researcher.post("/api/chat/sessions", json={"settings": {"model_id": model["id"], "gym": {"id": GYM}}, "message": "Show me a task."})
        assert chat.status_code == 201, chat.text
        await drain(platform, timeout=600)
        answered = (await researcher.get(f"/api/chat/sessions/{chat.json()['id']}")).json()
        events = (await researcher.get(f"/api/chat/sessions/{chat.json()['id']}/events")).json()["items"]
        assert (answered["status"], answered["turns"], answered["tool_calls"]) == ("idle", 1, 1), events
        assert [(event["tool_name"], event["status"]) for event in events if event["type"] == "tool_result"] == [("get_task", "ok")], events
    asked = await researcher.post(f"/api/tasks/{task['id']}/reviews", json={})
    assert asked.status_code == 202, asked.text
    await drain(platform, timeout=600)
    review = (await researcher.get(f"/api/reviews/{asked.json()['id']}")).json()
    assert review["status"] == "completed" and review["checks"]["fail"] == 0, review["report"]
    assert {check["id"]: check["status"] for check in review["report"]["checks"]}["each_verifier"] == "pass", review["report"]

    # ---- seed databases of an uploaded gym. Its own one was built in the sandbox (the seed is package code);
    # a second one is added by uploading data, which is loaded on the host under the data-only rules.
    listing = (await researcher.get(f"/api/gyms/{GYM}/seeds")).json()
    (own,) = listing["items"]
    assert own["origin"] == "package" and own["default"] is True and own["template"]["available"] is True
    template = platform.envs.template_path(platform.registry.get(GYM))
    quiet = sql_dump(template, skip=("task_events",)).encode()
    added = await researcher.post(f"/api/gyms/{GYM}/seeds", files={"file": ("quiet.sql", quiet, "text/plain")}, data={"seed_id": "quiet", "name": "No history"})
    assert added.status_code == 201, added.text
    assert 0 < added.json()["template"]["total_rows"] < own["template"]["total_rows"]
    hostile_seed = b"ATTACH DATABASE '/tmp/x.db' AS x; INSERT INTO tasks (id) VALUES (load_extension('evil'));"
    refused = await researcher.post(f"/api/gyms/{GYM}/seeds", files={"file": ("evil.sql", hostile_seed, "text/plain")}, data={"seed_id": "evil"})
    assert refused.status_code == 422 and [seed["id"] for seed in (await researcher.get(f"/api/gyms/{GYM}/seeds")).json()["items"]] == ["default", "quiet"]

    # ---- the tool tests of an uploaded gym run in containers too, against every seed database.
    tested = await researcher.post(f"/api/gyms/{GYM}/tool-tests", json={"all_seeds": True, "tools": ["get_task", "update_task_status"]})
    assert tested.status_code == 200, tested.text
    reports = {report["seed_id"]: report for report in tested.json()["reports"]}
    assert set(reports) == {"default", "quiet"}
    failures = [(case["id"], case["problems"]) for case in reports["default"].get("cases", []) if not case["passed"]]
    assert reports["default"]["ok"] is True and failures == [], (reports["default"].get("error"), reports["default"]["totals"], failures[:5])
    assert reports["default"]["totals"]["passed"] > 0 and reports["default"]["totals"]["skipped"] == 0
    # The uploaded database has no task history, and one case expects two history entries: it fails there, honestly,
    # and every other case passes on the new data as well.
    failed_on_quiet = {case["id"]: case["problems"] for case in reports["quiet"].get("cases", []) if not case["passed"]}
    assert list(failed_on_quiet) == ["get_task_with_history"], (reports["quiet"].get("error"), failed_on_quiet)
    assert "events.#" in " ".join(failed_on_quiet["get_task_with_history"])
    assert reports["quiet"]["totals"]["passed"] == reports["default"]["totals"]["passed"] - 1

    # ---- reset: the package's own database is rebuilt in the sandbox, the uploaded one from its file. Same data as before.
    assert (await researcher.post(f"/api/gyms/{GYM}/seeds/reset")).status_code == 403
    reset = await admin.post(f"/api/gyms/{GYM}/seeds/reset")
    assert reset.status_code == 200 and reset.json()["failed"] == 0, reset.text
    assert {seed["seed_id"]: seed["rows"] for seed in reset.json()["seeds"]} == {"default": own["template"]["total_rows"], "quiet": added.json()["template"]["total_rows"]}
    assert (await researcher.get(f"/api/gyms/{GYM}/database/tables/tasks", params={"page_size": 5})).json()["total"] == 158

    # ---- an activated version is immutable: uploading the same version again is refused.
    again = await upload(researcher, example_zip)
    assert again.status_code == 409


async def test_a_package_that_fails_validation_cannot_be_activated(researcher, admin, platform):
    """Break one tool: validation reports it and the version stays unusable."""
    source = (EXAMPLE_GYM / "tools" / "tasks.py").read_text(encoding="utf-8")
    broken = source.replace('"done": {"open"},', '"done": {"open", "in_progress"},')
    assert broken != source
    uploaded = await upload(researcher, zip_directory(EXAMPLE_GYM, replace={"tools/tasks.py": broken}))
    assert uploaded.status_code == 201, uploaded.text
    assert (await researcher.post(f"/api/gyms/{GYM}/versions/{VERSION}/validate")).status_code == 202
    await drain(platform, timeout=600)
    version = (await researcher.get(f"/api/gyms/{GYM}/versions/{VERSION}")).json()
    assert version["status"] == "invalid"
    failed = [check for check in version["validation_report"]["checks"] if check["status"] == "fail"]
    assert any("status_done_to_in_progress_is_invalid" in " ".join(check.get("problems") or []) + (check.get("detail") or "") for check in failed), failed
    assert (await admin.post(f"/api/gyms/{GYM}/versions/{VERSION}/activate")).status_code == 409
    assert (await researcher.get("/api/tasks", params={"gym_id": GYM})).json()["total"] == 0


async def test_hostile_package_code_is_contained(researcher, platform):
    """Code that runs at import time tries to reach the network and the host: it only harms its own validation."""
    marker = EXAMPLE_GYM.parent / "pwned-by-upload.txt"
    hostile = (
        "import os, socket\n"
        "try:\n    socket.create_connection(('1.1.1.1', 53), timeout=3)\n    REACHED = True\nexcept Exception:\n    REACHED = False\n"
        f"try:\n    open({str(marker)!r}, 'w').write('x')\nexcept Exception:\n    pass\n"
        "try:\n    open('/etc/passwd', 'a').write('x')\nexcept Exception:\n    pass\n"
        "assert not REACHED, 'network reachable from the sandbox'\n"
        "from .tasks import assign_task, create_task, get_task, list_lists, search_tasks, search_users, update_task_status\n"
    )
    uploaded = await upload(researcher, zip_directory(EXAMPLE_GYM, replace={"tools/__init__.py": hostile}))
    assert uploaded.status_code == 201, uploaded.text
    tools = (await researcher.get(f"/api/gyms/{GYM}/versions/{VERSION}/tools")).json()
    # The import succeeded *because* the network was unreachable (the assert in the hostile module held).
    assert tools["discovery"]["available"] is True and tools["discovery"]["import_error"] is None, tools["discovery"]
    assert not marker.exists()


async def test_malicious_archives_are_rejected_before_anything_runs(researcher):
    def archive(entries: dict[str, bytes]) -> bytes:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as handle:
            for name, content in entries.items():
                handle.writestr(name, content)
        return buffer.getvalue()

    manifest = (EXAMPLE_GYM / "gym.json").read_bytes()
    traversal = await upload(researcher, archive({"gym.json": manifest, "../../outside.py": b"print('escaped')"}))
    assert traversal.status_code == 422 and "outside" in traversal.text.lower() or traversal.status_code == 422
    absolute = await upload(researcher, archive({"gym.json": manifest, "/etc/cron.d/job": b"* * * * * root id"}))
    assert absolute.status_code == 422
    bomb = await upload(researcher, archive({"gym.json": manifest, "seed/big.bin": b"\0" * (150 * 1024 * 1024)}))
    assert bomb.status_code in (413, 422), bomb.text[:300]
    not_a_zip = await upload(researcher, b"MZ\x90\x00 this is not a zip archive")
    assert not_a_zip.status_code == 422
    no_manifest = await upload(researcher, archive({"readme.txt": b"hello"}))
    assert no_manifest.status_code == 422
    builtin = (EXAMPLE_GYM / "gym.json").read_text(encoding="utf-8").replace('"id": "todo_list"', '"id": "helpdesk"')
    shadowing = await upload(researcher, zip_directory(EXAMPLE_GYM, replace={"gym.json": builtin}))
    assert shadowing.status_code == 409  # an upload can never replace a built-in gym
    assert (await researcher.get(f"/api/gyms/{GYM}/versions/{VERSION}")).status_code == 404
