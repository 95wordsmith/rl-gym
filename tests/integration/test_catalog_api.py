"""Tasks, models, databases & snapshots, gyms, settings and the audit log through the HTTP API."""

from __future__ import annotations

import sqlite3

from platform_fixtures import EASY_TASK, MEDIUM_TASK, drain
from rlgym_platform.models import ModelEntry


# ------------------------------------------------------------------------------------------------- tasks
async def _copy_of(client, task_id: str = EASY_TASK, name: str = "My copy") -> dict:
    created = await client.post(f"/api/tasks/{task_id}/duplicate", json={"name": name})
    assert created.status_code == 201, created.text
    return created.json()


async def test_task_listing_filters_and_facets(viewer):
    everything = (await viewer.get("/api/tasks", params={"page_size": 100})).json()
    assert everything["total"] == 10 and all(task["gym_id"] == "helpdesk" for task in everything["items"])
    assert (await viewer.get("/api/tasks", params={"difficulty": "easy"})).json()["total"] == 3
    assert (await viewer.get("/api/tasks", params={"difficulty": "hard", "validation_status": "validated"})).json()["total"] == 3
    assert (await viewer.get("/api/tasks", params={"q": "duplicate"})).json()["items"][0]["id"] == MEDIUM_TASK
    assert (await viewer.get("/api/tasks", params={"benchmark": "helpdesk-v1"})).json()["total"] == 10
    assert (await viewer.get("/api/tasks", params={"gym_id": "nope"})).json()["total"] == 0
    facets = (await viewer.get("/api/tasks/facets")).json()
    assert "helpdesk-v1" in facets["benchmarks"] and "ticket_updates" in facets["categories"] and "priority" in facets["tags"]
    exported = await viewer.get(f"/api/tasks/{EASY_TASK}/export")
    assert exported.status_code == 200 and "attachment" in exported.headers["content-disposition"] and exported.json()["user_prompt"]


async def test_create_edit_validate_and_delete_a_task(researcher, platform, scripted_model_id):
    copy = await _copy_of(researcher)
    assert copy["source"] == "user" and copy["validation_status"] == "draft" and copy["id"] != EASY_TASK

    # Preview: exactly what an agent would receive.
    preview = (await researcher.post("/api/tasks/preview", json={"definition": copy["definition"]})).json()
    assert copy["definition"]["user_prompt"] in preview["user_prompt"] and len(preview["tools"]) == 20
    assert "customer-support" in preview["system_message"] or "helpdesk" in preview["system_message"].lower()

    # Verifier dry-run: against the untouched initial state the task must not pass...
    dry_run = (await researcher.post("/api/tasks/test-verifiers", json={"definition": copy["definition"]})).json()
    assert dry_run["against"] == "initial_state" and dry_run["report"]["success"] is False
    # ...and against an environment in which the work was done by hand (Tool Explorer) it passes.
    env_id = (await researcher.post("/envs", json={"gym_id": "helpdesk"})).json()["instance"]["id"]
    for action in copy["definition"]["oracle_solution"]:
        await researcher.post(f"/envs/{env_id}/step", json=action)
    by_hand = (await researcher.post("/api/tasks/test-verifiers", json={"definition": copy["definition"], "instance_id": env_id})).json()
    assert by_hand["instance_id"] == env_id and by_hand["report"]["success"] is True
    assert all(result["passed"] for result in by_hand["report"]["verifier_results"])

    # Validation is queued and produces a report with every check.
    assert (await researcher.post(f"/api/tasks/{copy['id']}/validate")).status_code == 202
    await drain(platform)
    validated = (await researcher.get(f"/api/tasks/{copy['id']}")).json()
    assert validated["validation_status"] == "validated" and validated["validation_report"]["valid"] is True
    assert {check["id"] for check in validated["validation_report"]["checks"]} >= {"solvable", "not_trivial", "deterministic", "collateral_check"}

    # What the replay did is kept with the verdict: every call of the golden solution with the output the tool returned.
    golden = validated["validation_report"]["golden_run"]
    assert golden["success"] is True and golden["terminal_reward"] == 1.0 and golden["final_state_hash"]
    assert [step["tool_name"] for step in golden["steps"]] == [action["tool_name"] for action in validated["definition"]["oracle_solution"]]
    assert all(step["status"] == "ok" and step["output"]["ok"] is True and len(step["output_sha256"]) == 64 and not step["output_truncated"] for step in golden["steps"])
    assert golden["verifier_results"] and all(result["passed"] for result in golden["verifier_results"])

    plain = (await researcher.get(f"/api/tasks/{copy['id']}/export")).json()
    assert "proof" not in plain and "golden_run" not in plain and plain["oracle_solution"]
    with_proof = await researcher.get(f"/api/tasks/{copy['id']}/export", params={"proof": "true"})
    assert with_proof.headers["content-disposition"].endswith('.task-with-proof.json"')
    document = with_proof.json()
    assert document["task"] == plain and document["proof"]["current"] is True and document["proof"]["validation_status"] == "validated"
    assert document["proof"]["golden_run"] == golden and document["proof"]["starting_database"]
    assert {check["id"] for check in document["proof"]["checks"]} >= {"solvable", "deterministic"}

    # Editing the definition makes the validation stale; restricting tools changes the preview.
    definition = {**validated["definition"], "tool_policy": {"allow_writes": True, "allowed_tools": ["get_ticket", "set_ticket_priority"]}}
    edited = await researcher.put(f"/api/tasks/{copy['id']}", json={"definition": definition})
    assert edited.status_code == 200 and edited.json()["validation_status"] == "draft"
    narrowed = (await researcher.post("/api/tasks/preview", json={"definition": definition})).json()
    assert sorted(tool["name"] for tool in narrowed["tools"]) == ["get_ticket", "set_ticket_priority"]

    # A task without runs is deleted; one with runs is archived and its runs stay readable.
    assert (await researcher.delete(f"/api/tasks/{copy['id']}")).json()["archived"] is False
    assert (await researcher.get(f"/api/tasks/{copy['id']}")).status_code == 404
    used = await _copy_of(researcher, name="Used copy")
    run = await researcher.post("/api/runs", json={"task_id": used["id"], "model_id": scripted_model_id})
    assert run.status_code == 201
    await drain(platform)
    assert (await researcher.delete(f"/api/tasks/{used['id']}")).json()["archived"] is True
    assert (await researcher.get("/api/tasks", params={"q": "Used copy"})).json()["total"] == 0
    assert (await researcher.get("/api/tasks", params={"q": "Used copy", "include_archived": True})).json()["total"] == 1
    assert (await researcher.get(f"/api/runs/{run.json()['id']}")).json()["config"]["task"]["name"] == "Used copy"


async def test_invalid_task_definitions_are_rejected_with_field_errors(researcher):
    base = (await researcher.get(f"/api/tasks/{EASY_TASK}")).json()["definition"]
    base.pop("id")
    for change in (
        {"gym": {"id": "no_such_gym"}},
        {"difficulty": "impossible"},
        {"user_prompt": ""},
        {"verifiers": [{"id": "x", "type": "sql", "query": "DELETE FROM tickets", "expect": {"row_count": 0}}]},
        {"oracle_solution": [{"tool_name": "no_such_tool", "arguments": {}}]},
        {"limits": {"max_steps": 0}},
    ):
        response = await researcher.post("/api/tasks", json={"definition": {**base, **change}})
        assert response.status_code in (404, 422), (change, response.status_code, response.text[:200])
    assert (await researcher.get("/api/tasks")).json()["total"] == 10


async def test_a_task_whose_oracle_does_not_solve_it_is_marked_invalid(researcher, platform):
    definition = (await researcher.get(f"/api/tasks/{EASY_TASK}")).json()["definition"]
    definition.pop("id")
    definition.update(name="Broken oracle", benchmark=None, oracle_solution=[{"tool_name": "get_ticket", "arguments": {"ticket_id": "T-1107"}}])
    created = await researcher.post("/api/tasks", json={"definition": definition, "validate_now": True})
    assert created.status_code == 201, created.text
    await drain(platform)
    task = (await researcher.get(f"/api/tasks/{created.json()['id']}")).json()
    assert task["validation_status"] == "invalid" and task["validation_report"]["valid"] is False
    failed = [check["id"] for check in task["validation_report"]["checks"] if check["status"] == "fail"]
    assert "solvable" in failed


async def test_system_message_templates(researcher, viewer):
    created = await researcher.post("/api/templates", json={"name": "Strict agent", "content": "Only do what is asked. {{gym_instructions}}"})
    assert created.status_code == 201, created.text
    template_id = created.json()["id"]
    assert template_id in [item["id"] for item in (await viewer.get("/api/templates")).json()["items"]]
    assert (await researcher.put(f"/api/templates/{template_id}", json={"name": "Strict agent v2", "content": "Do only what is asked."})).status_code == 200
    assert (await viewer.put(f"/api/templates/{template_id}", json={"name": "x", "content": "y"})).status_code == 403
    assert (await researcher.delete(f"/api/templates/{template_id}")).status_code == 200


# ------------------------------------------------------------------------------------------------ models
SECRET = "sk-test-0123456789abcdefghijklmnopqrstuvwxyz"


async def test_credentials_are_encrypted_masked_and_never_returned(researcher, admin, platform, caplog):
    created = await researcher.post(
        "/api/models",
        json={"display_name": "Hosted model", "provider": "openai_compatible", "model_identifier": "some-model", "endpoint": "https://llm.example.test/v1", "api_key": SECRET, "price_input_per_million": 1.5, "price_output_per_million": 6},
    )
    assert created.status_code == 201, created.text
    model = created.json()
    assert model["has_api_key"] is True and model["api_key_masked"].endswith(SECRET[-4:]) and len(model["api_key_masked"]) <= 12
    assert "api_key" not in model and "api_key_encrypted" not in model
    for response in (created, await researcher.get(f"/api/models/{model['id']}"), await researcher.get("/api/models"), await admin.get("/api/audit")):
        assert SECRET not in response.text

    async with platform.session() as session:
        stored = await session.get(ModelEntry, model["id"])
        assert stored.api_key_encrypted and SECRET not in stored.api_key_encrypted
        assert platform.box.decrypt(stored.api_key_encrypted) == SECRET
    assert SECRET not in caplog.text

    # Updating other fields keeps the key; re-pointing the endpoint without re-entering it is refused.
    renamed = await researcher.patch(f"/api/models/{model['id']}", json={"display_name": "Hosted model (renamed)"})
    assert renamed.status_code == 200 and renamed.json()["has_api_key"] is True
    moved = await researcher.patch(f"/api/models/{model['id']}", json={"endpoint": "https://attacker.example.test/v1"})
    assert moved.status_code == 422 and moved.json()["error"]["details"]["field"] == "api_key"
    draft = await researcher.post("/api/models/test", json={"id": model["id"], "endpoint": "https://attacker.example.test/v1"})
    assert draft.status_code == 422
    moved_with_key = await researcher.patch(f"/api/models/{model['id']}", json={"endpoint": "https://other.example.test/v1", "api_key": SECRET + "2"})
    assert moved_with_key.status_code == 200
    cleared = await researcher.patch(f"/api/models/{model['id']}", json={"api_key": ""})
    assert cleared.status_code == 200 and cleared.json()["has_api_key"] is False

    audit = (await admin.get("/api/audit", params={"action": "model."})).json()["items"]
    assert {entry["action"] for entry in audit} >= {"model.created", "model.updated"}


async def test_connection_tests_report_real_outcomes(researcher, scripted_model_id):
    scripted = (await researcher.post(f"/api/models/{scripted_model_id}/test")).json()
    assert scripted["ok"] is True and "scripted" in scripted["message"].lower()
    unreachable = await researcher.post(
        "/api/models/test", json={"display_name": "Nothing listens here", "provider": "ollama", "model_identifier": "llama3.2", "endpoint": "http://127.0.0.1:9", "timeout_seconds": 3}
    )
    assert unreachable.status_code == 200 and unreachable.json()["ok"] is False and unreachable.json()["message"]
    listing = (await researcher.get("/api/models")).json()["items"]
    assert [m["provider"] for m in listing] == ["scripted"] and listing[0]["is_scripted"] is True  # the draft was not saved


async def test_model_validation_and_the_scripted_model(researcher, admin, scripted_model_id):
    for body in (
        {"display_name": "", "provider": "ollama", "model_identifier": "x"},
        {"display_name": "X", "provider": "made_up", "model_identifier": "x"},
        {"display_name": "X", "provider": "openai_compatible", "model_identifier": "x"},  # needs an endpoint
        {"display_name": "X", "provider": "ollama", "model_identifier": "x", "temperature": 9},
        {"display_name": "X", "provider": "ollama", "model_identifier": "x", "price_input_per_million": -1},
        {"display_name": "X", "provider": "ollama", "model_identifier": "x", "endpoint": "file:///etc/passwd"},
    ):
        assert (await researcher.post("/api/models", json=body)).status_code == 422, body
    # The built-in scripted model belongs to nobody: researchers cannot touch it, and nobody can turn it into a real provider.
    assert (await researcher.patch(f"/api/models/{scripted_model_id}", json={"display_name": "x"})).status_code == 403
    assert (await admin.patch(f"/api/models/{scripted_model_id}", json={"provider": "openai"})).status_code == 409
    local = (await researcher.post("/api/models", json={"display_name": "Local", "provider": "ollama", "model_identifier": "llama3.2"})).json()
    assert local["price_input_per_million"] == 0 and local["is_scripted"] is False


# ------------------------------------------------------------------------------------ databases & snapshots
def _sqlite_bytes(tmp_path, statements: list[str]) -> bytes:
    path = tmp_path / "upload.sqlite"
    connection = sqlite3.connect(path)
    for statement in statements:
        connection.execute(statement)
    connection.commit()
    connection.close()
    return path.read_bytes()


async def test_upload_browse_query_and_snapshot_a_database(researcher, viewer, tmp_path):
    data = _sqlite_bytes(tmp_path, ["CREATE TABLE cities (id INTEGER PRIMARY KEY, name TEXT NOT NULL, population INTEGER)", "INSERT INTO cities (name, population) VALUES ('Reykjavik', 139000), ('Akureyri', 19000)"])
    uploaded = await researcher.post("/api/databases/upload", files={"file": ("cities.sqlite", data, "application/octet-stream")}, data={"name": "Cities"})
    assert uploaded.status_code == 201, uploaded.text
    database_id = uploaded.json()["id"]

    detail = (await viewer.get(f"/api/databases/{database_id}")).json()
    assert [table["name"] for table in detail["schema"]["tables"]] == ["cities"] and detail["schema"]["tables"][0]["row_count"] == 2
    assert detail["kind"] == "sqlite_upload" and detail["usable_as_initial_state"] is True
    rows = (await viewer.get(f"/api/databases/{database_id}/tables/cities")).json()
    assert rows["total"] == 2 and rows["columns"] == ["id", "name", "population"]

    query = await researcher.post(f"/api/databases/{database_id}/query", json={"sql": "SELECT name FROM cities WHERE population > 20000 ORDER BY name"})
    assert query.status_code == 200 and query.json()["rows"] == [["Reykjavik"]]
    for statement in ("UPDATE cities SET population = 0", "DROP TABLE cities", "ATTACH DATABASE '/tmp/x.db' AS x", "SELECT 1; DELETE FROM cities", "PRAGMA journal_mode = DELETE", "SELECT load_extension('x')"):
        assert (await researcher.post(f"/api/databases/{database_id}/query", json={"sql": statement})).status_code == 422, statement
    assert (await viewer.post(f"/api/databases/{database_id}/query", json={"sql": "SELECT 1"})).status_code == 403
    assert (await viewer.get(f"/api/databases/{database_id}/tables/cities")).json()["total"] == 2  # nothing was changed

    compatibility = (await viewer.get(f"/api/databases/{database_id}/compatibility", params={"gym_id": "helpdesk"})).json()
    assert compatibility["compatible"] is False and "tickets" in compatibility["missing_tables"]

    snapshot = await researcher.post(f"/api/databases/{database_id}/snapshot", json={"label": "cities v1"})
    assert snapshot.status_code == 201, snapshot.text
    assert snapshot.json()["id"] in [item["id"] for item in (await viewer.get("/api/snapshots")).json()["items"]]
    assert (await researcher.delete(f"/api/databases/{database_id}")).status_code == 200
    assert (await viewer.get(f"/api/databases/{database_id}")).status_code == 404


async def test_database_uploads_are_validated(researcher, platform, tmp_path, admin):
    not_sqlite = await researcher.post("/api/databases/upload", files={"file": ("x.sqlite", b"this is not a database", "application/octet-stream")}, data={"name": "Bad"})
    assert not_sqlite.status_code == 422
    empty = await researcher.post("/api/databases/upload", files={"file": ("x.sqlite", b"", "application/octet-stream")}, data={"name": "Empty"})
    assert empty.status_code == 422

    assert (await admin.patch("/api/settings", json={"max_database_upload_mb": 1})).status_code == 200
    big = _sqlite_bytes(tmp_path, ["CREATE TABLE blobs (data BLOB)", "INSERT INTO blobs VALUES (randomblob(2500000))"])
    too_big = await researcher.post("/api/databases/upload", files={"file": ("big.sqlite", big, "application/octet-stream")}, data={"name": "Big"})
    assert too_big.status_code == 413, too_big.text[:200]
    assert (await researcher.get("/api/databases")).json()["items"] == [] or all(item["kind"] != "sqlite_upload" for item in (await researcher.get("/api/databases")).json()["items"])


async def test_sql_dump_import_is_sandboxed_to_its_own_database(researcher):
    dump = b"CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT);\nINSERT INTO notes (body) VALUES ('one'), ('two');\n"
    imported = await researcher.post("/api/databases/import", files={"file": ("notes.sql", dump, "text/plain")}, data={"name": "Notes"})
    assert imported.status_code == 201, imported.text
    rows = (await researcher.get(f"/api/databases/{imported.json()['id']}/tables/notes")).json()
    assert rows["total"] == 2
    for hostile in (b"ATTACH DATABASE '/etc/passwd' AS p;", b"CREATE TABLE t (x);\nPRAGMA writable_schema = 1;", b"SELECT load_extension('evil');", b".read /etc/passwd\n"):
        response = await researcher.post("/api/databases/import", files={"file": ("x.sql", hostile, "text/plain")}, data={"name": "Hostile"})
        assert response.status_code == 422, hostile
    assert len((await researcher.get("/api/databases")).json()["items"]) == 1


async def test_snapshot_compare_and_task_initial_state(researcher, platform, scripted_model_id):
    """Snapshot the template, change an environment, snapshot that, compare — then start a task from it."""
    base = (await researcher.post("/api/gyms/helpdesk/snapshots", json={"label": "pristine"})).json()
    env_id = (await researcher.post("/envs", json={"gym_id": "helpdesk"})).json()["instance"]["id"]
    step = await researcher.post(f"/envs/{env_id}/step", json={"tool_name": "set_ticket_priority", "arguments": {"ticket_id": "T-1107", "priority": "urgent"}})
    assert step.json()["info"]["tool_status"] == "ok"
    changed = (await researcher.post(f"/envs/{env_id}/snapshots", json={"label": "already urgent"})).json()

    comparison = (await researcher.get("/api/snapshots/compare", params={"a": base["id"], "b": changed["id"]})).json()
    assert comparison["identical"] is False and comparison["diff"]["summary"]["total_changes"] == 2
    assert set(comparison["diff"]["summary"]["tables"]) == {"tickets", "ticket_events"}
    detail = (await researcher.get(f"/api/snapshots/{changed['id']}")).json()
    assert detail["label"] == "already urgent" and detail["gym_id"] == "helpdesk" and detail["references"]["task_ids"] == []

    # A task that starts from the changed snapshot: the oracle's change is already there, so "do nothing" differs.
    task = (await researcher.post(f"/api/tasks/{EASY_TASK}/duplicate", json={"name": "From snapshot"})).json()
    definition = {**task["definition"], "initial_state": {"type": "snapshot", "snapshot_id": changed["id"]}}
    saved = await researcher.put(f"/api/tasks/{task['id']}", json={"definition": definition})
    assert saved.status_code == 200, saved.text
    run = await researcher.post("/api/runs", json={"task_id": task["id"], "model_id": scripted_model_id})
    assert run.status_code == 201, run.text
    await drain(platform)
    finished = (await researcher.get(f"/api/runs/{run.json()['id']}")).json()
    assert finished["initial_state_hash"] == changed["snapshot_hash"] != base["snapshot_hash"]
    # The snapshot cannot be deleted while a task references it.
    assert (await researcher.get(f"/api/snapshots/{changed['id']}")).json()["references"]["task_ids"] == [task["id"]]
    blocked = await researcher.delete(f"/api/snapshots/{changed['id']}")
    assert blocked.status_code == 409


# -------------------------------------------------------------------------------------------------- gyms
async def test_gym_catalog_tools_and_database_browser(viewer, researcher, admin):
    gyms = (await viewer.get("/api/gyms")).json()["items"]
    assert [gym["id"] for gym in gyms] == ["helpdesk"] and gyms[0]["tool_count"] == 20 and gyms[0]["task_count"] == 10
    gym = (await viewer.get("/api/gyms/helpdesk")).json()
    assert gym["trusted"] is True and gym["readme"].startswith("#") and len(gym["tools"]) == 20
    assert gym["environment"]["principal"]["user_id"] == "agent_007" and "tier2_agent" in gym["environment"]["roles"]

    tools = (await viewer.get("/api/gyms/helpdesk/tools")).json()["items"]
    tool = next(tool for tool in tools if tool["name"] == "update_ticket_status")
    assert tool["read_only"] is False and tool["input_schema"]["required"] == ["ticket_id", "status"] and tool["permissions"]
    everywhere = (await viewer.get("/api/tools", params={"q": "ticket", "read_only": True})).json()["items"]
    assert everywhere and all(item["gym_id"] == "helpdesk" and item["read_only"] for item in everywhere)

    database = (await viewer.get("/api/gyms/helpdesk/database")).json()
    assert len(database["schema"]["tables"]) == 13 and database["total_rows"] == 3988
    assert sum(table["row_count"] for table in database["schema"]["tables"]) == 3988
    page = (await viewer.get("/api/gyms/helpdesk/database/tables/tickets", params={"page_size": 5, "sort": "-created_at", "q": "refund"})).json()
    assert 0 < len(page["rows"]) <= 5 and page["total"] >= len(page["rows"])
    assert (await viewer.get("/api/gyms/helpdesk/database/tables/sqlite_master")).status_code == 404
    assert (await viewer.get("/api/gyms/helpdesk/database/tables/tickets;drop")).status_code == 404

    counted = (await researcher.post("/api/gyms/helpdesk/database/query", json={"sql": "SELECT status, COUNT(*) AS n FROM tickets GROUP BY status ORDER BY status"})).json()
    assert counted["columns"] == ["status", "n"] and sum(row[1] for row in counted["rows"]) > 100
    assert (await researcher.post("/api/gyms/helpdesk/database/query", json={"sql": "DELETE FROM tickets"})).status_code == 422

    assert (await researcher.post("/api/gyms/helpdesk/database/reset")).status_code == 403
    before = (await researcher.post("/api/gyms/helpdesk/snapshots", json={"label": "before reset"})).json()["snapshot_hash"]
    reset = await admin.post("/api/gyms/helpdesk/database/reset")
    assert reset.status_code == 200, reset.text
    after = (await researcher.post("/api/gyms/helpdesk/snapshots", json={"label": "after reset"})).json()["snapshot_hash"]
    assert after == before  # the seed is deterministic: a rebuilt template is byte-for-byte the same logical state


async def test_builtin_gyms_cannot_be_archived_or_deleted(admin):
    assert (await admin.delete("/api/gyms/helpdesk/versions/1.0.0")).status_code == 409
    assert (await admin.get("/api/gyms/helpdesk")).status_code == 200
    assert (await admin.get("/api/gyms/unknown")).status_code == 404


# ------------------------------------------------------------------------------------- settings and audit
async def test_runtime_settings_are_validated_and_audited(admin, researcher, viewer):
    settings = (await viewer.get("/api/settings")).json()
    assert settings["values"]["retention_days"] == 7 and settings["values"]["default_batch_concurrency"] == 4
    assert {item["key"] for item in settings["schema"]} == set(settings["values"])
    assert (await researcher.patch("/api/settings", json={"retention_days": 30})).status_code == 403
    changed = await admin.patch("/api/settings", json={"retention_days": 30, "default_batch_concurrency": 2})
    assert changed.status_code == 200 and changed.json()["values"]["retention_days"] == 30
    for bad in ({"retention_days": -1}, {"default_batch_concurrency": 0}, {"default_batch_concurrency": 10_000}, {"no_such_setting": 1}, {"retention_days": "soon"}):
        assert (await admin.patch("/api/settings", json=bad)).status_code == 422, bad
    assert (await viewer.get("/api/settings")).json()["values"]["retention_days"] == 30

    entries = (await admin.get("/api/audit", params={"action": "settings."})).json()["items"]
    assert entries and entries[0]["action"] == "settings.updated" and entries[0]["actor_email"] and "retention_days" in str(entries[0]["detail"])
    assert (await researcher.get("/api/audit")).status_code == 403


async def test_storage_report_and_retention_cleanup(admin, researcher, platform, scripted_model_id):
    run = await researcher.post("/api/runs", json={"task_id": EASY_TASK, "model_id": scripted_model_id})
    await drain(platform)
    storage = (await admin.get("/api/system/storage")).json()
    assert storage["total_bytes"] > 0 and storage["bytes"]["run_and_explorer_databases"] > 0 and storage["bytes"]["snapshots"] > 0

    assert (await researcher.post("/api/system/cleanup", json={"dry_run": True})).status_code == 403
    preview = (await admin.post("/api/system/cleanup", json={"dry_run": True, "retention_days": 0})).json()
    assert preview["dry_run"] is True and preview["run_databases"] >= 1 and preview["bytes_freed"] > 0
    assert (await researcher.get(f"/api/runs/{run.json()['id']}/state")).json()["source"] == "run_database"  # a dry run deletes nothing

    cleaned = (await admin.post("/api/system/cleanup", json={"retention_days": 0})).json()
    assert cleaned["dry_run"] is False and cleaned["run_databases"] >= 1
    assert (await admin.get("/api/system/storage")).json()["bytes"]["run_and_explorer_databases"] < storage["bytes"]["run_and_explorer_databases"]
    # The run record, its events and its final snapshot outlive the working copy of its database.
    kept = (await researcher.get(f"/api/runs/{run.json()['id']}")).json()
    assert kept["status"] == "succeeded" and kept["last_seq"] > 0
    state = await researcher.get(f"/api/runs/{run.json()['id']}/state")
    assert state.status_code in (200, 410)
    assert (await admin.get("/api/audit", params={"action": "system.cleanup"})).json()["items"]


async def test_default_system_message_of_a_gym(researcher, viewer):
    path = "/api/gyms/helpdesk/system-message"
    original = (await viewer.get(path)).json()
    assert original["source"] == "gym" and original["content"].startswith("You are a customer support agent")
    assert (await viewer.get("/api/gyms/helpdesk")).json()["system_message"] == original

    assert (await viewer.put(path, json={"content": "Mine."})).status_code == 403
    changed = (await researcher.put(path, json={"content": "  You answer in rhymes.  "})).json()
    assert (changed["content"], changed["source"], changed["gym_default"]) == ("You answer in rhymes.", "platform", original["content"])
    assert (await researcher.put(path, json={"content": "   "})).status_code == 422

    assert (await researcher.put(path, json={"content": None})).json() == original
    # Saving the gym's own text again is the same as restoring it.
    assert (await researcher.put(path, json={"content": original["content"]})).json()["source"] == "gym"
    assert (await viewer.get("/api/gyms/nope/system-message")).status_code == 404
