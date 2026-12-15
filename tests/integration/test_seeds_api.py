"""Seed databases (several per gym: list, upload, default, reset, delete) and on-demand tool tests over HTTP."""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

from platform_fixtures import EASY_TASK, drain
from platform_fixtures import sql_dump as _sql_dump

PACKAGE_SEED = "default"


# ------------------------------------------------------------------------------------------------ helpers
def _template(platform) -> Path:
    return platform.envs.template_path(platform.registry.get("helpdesk"))


async def _upload(client, content: bytes, filename: str = "small.sql", gym: str = "helpdesk", **fields):
    return await client.post(f"/api/gyms/{gym}/seeds", files={"file": (filename, content, "application/octet-stream")}, data={k: str(v) for k, v in fields.items()})


async def _small_seed(client, platform, **fields) -> dict:
    """Upload the helpdesk data without its knowledge-base articles as seed database ``small``."""
    dump = _sql_dump(_template(platform), skip=("kb_articles",)).encode()
    response = await _upload(client, dump, seed_id="small", name="Small office", description="No knowledge base", **fields)
    assert response.status_code == 201, response.text
    return response.json()


# ------------------------------------------------------------------------------------------------ listing
async def test_a_gym_lists_its_seed_databases(viewer):
    listing = (await viewer.get("/api/gyms/helpdesk/seeds")).json()
    assert listing["default_seed_id"] == listing["package_default_seed_id"] == PACKAGE_SEED
    assert ".sql" in listing["accepted_formats"] and ".sqlite" in listing["accepted_formats"]
    (seed,) = listing["items"]
    assert seed["origin"] == "package" and seed["default"] is True and seed["deletable"] is False and seed["task_count"] == 0
    template = seed["template"]
    assert template["available"] is True and template["total_rows"] == 3988 and template["table_count"] == 13
    assert template["principal"]["user_id"] == "agent_007" and template["initial_time"].startswith("2026-01-15T09:00:00")

    detail = (await viewer.get(f"/api/gyms/helpdesk/seeds/{PACKAGE_SEED}")).json()
    assert {table["name"] for table in detail["template"]["schema"]["tables"]} >= {"tickets", "customers", "kb_articles"}
    assert (await viewer.get("/api/gyms/helpdesk/seeds/nope")).status_code == 404
    assert (await viewer.get("/api/gyms/nope/seeds")).status_code == 404
    # The gym documentation names its seed databases too.
    gym = (await viewer.get("/api/gyms/helpdesk")).json()
    assert [seed["id"] for seed in gym["database"]["seeds"]] == [PACKAGE_SEED]


# ------------------------------------------------------------------------------------------------- upload
async def test_upload_a_seed_database_and_work_on_it(researcher, viewer, admin, platform, scripted_model_id):
    dump = _sql_dump(_template(platform), skip=("kb_articles",)).encode()

    # A dry run reports what the file contains without storing anything.
    check = await researcher.post("/api/gyms/helpdesk/seeds/check", files={"file": ("small.sql", dump, "text/plain")})
    assert check.status_code == 200, check.text
    checked = check.json()
    assert checked["compatible"] is True and checked["tables"]["kb_articles"] == 0 and checked["tables"]["tickets"] > 100
    assert checked["principal"]["user_id"] == "agent_007" and any("kb_articles" in note for note in checked["notes"])
    assert len((await viewer.get("/api/gyms/helpdesk/seeds")).json()["items"]) == 1

    assert (await _upload(viewer, dump, seed_id="small")).status_code == 403
    assert (await _upload(researcher, dump, seed_id="small", make_default="true")).status_code == 403  # choosing the default is an admin decision
    created = await _small_seed(researcher, platform)
    assert created["id"] == "small" and created["origin"] == "uploaded" and created["kind"] == "sql" and created["default"] is False
    assert created["deletable"] is True and created["check"]["compatible"] is True
    assert created["template"]["available"] is True and created["template"]["total_rows"] == checked["total_rows"] < 3988
    assert (await _upload(researcher, dump, seed_id="small")).status_code == 422  # the id is taken

    listing = (await viewer.get("/api/gyms/helpdesk/seeds")).json()
    assert [seed["id"] for seed in listing["items"]] == [PACKAGE_SEED, "small"] and listing["default_seed_id"] == PACKAGE_SEED

    # Browsing and querying take the seed database as a parameter; the default one is untouched.
    database = (await viewer.get("/api/gyms/helpdesk/database", params={"seed_id": "small"})).json()
    assert database["seed_id"] == "small" and database["total_rows"] == checked["total_rows"]
    assert (await viewer.get("/api/gyms/helpdesk/database")).json()["total_rows"] == 3988
    page = (await viewer.get("/api/gyms/helpdesk/database/tables/kb_articles", params={"seed_id": "small"})).json()
    assert page["total"] == 0
    counted = (await researcher.post("/api/gyms/helpdesk/database/query", params={"seed_id": "small"}, json={"sql": "SELECT COUNT(*) AS n FROM kb_articles"})).json()
    assert counted["rows"] == [[0]]
    assert (await viewer.get("/api/gyms/helpdesk/database", params={"seed_id": "nope"})).status_code == 404

    # An environment (Tool Explorer / API) started from the uploaded seed sees its data.
    env = await researcher.post("/envs", json={"gym_id": "helpdesk", "initial_state": {"type": "seed_database", "seed_id": "small"}})
    assert env.status_code == 201, env.text
    env_id = env.json()["instance"]["id"]
    articles = (await researcher.post(f"/envs/{env_id}/step", json={"tool_name": "search_kb_articles", "arguments": {"query": "refund"}})).json()
    assert articles["info"]["tool_status"] == "ok" and articles["observation"]["data"]["data"]["articles"] == []
    missing = await researcher.post("/envs", json={"gym_id": "helpdesk", "initial_state": {"type": "seed_database", "seed_id": "nope"}})
    assert missing.status_code == 422

    # A task that starts from the uploaded seed: preview, validation and a run all use that database.
    task = (await researcher.post(f"/api/tasks/{EASY_TASK}/duplicate", json={"name": "On the small office"})).json()
    definition = {**task["definition"], "initial_state": {"type": "seed_database", "seed_id": "small"}}
    saved = await researcher.put(f"/api/tasks/{task['id']}", json={"definition": definition})
    assert saved.status_code == 200, saved.text
    unknown = await researcher.put(f"/api/tasks/{task['id']}", json={"definition": {**definition, "initial_state": {"type": "seed_database", "seed_id": "nope"}}})
    assert unknown.status_code == 422 and "seed database" in unknown.json()["error"]["message"]
    preview = await researcher.post("/api/tasks/preview", json={"definition": definition})
    assert preview.status_code == 200, preview.text
    dry_run = (await researcher.post("/api/tasks/test-verifiers", json={"definition": definition})).json()
    assert dry_run["against"] == "initial_state" and dry_run["report"]["success"] is False
    assert (await researcher.post(f"/api/tasks/{task['id']}/validate")).status_code == 202
    await drain(platform)
    validated = (await researcher.get(f"/api/tasks/{task['id']}")).json()
    assert validated["validation_status"] == "validated", validated["validation_report"]
    run = await researcher.post("/api/runs", json={"task_id": task["id"], "model_id": scripted_model_id})
    assert run.status_code == 201, run.text
    await drain(platform)
    finished = (await researcher.get(f"/api/runs/{run.json()['id']}")).json()
    assert finished["status"] == "succeeded" and finished["success"] is True
    default_hash = (await researcher.post("/api/gyms/helpdesk/snapshots", json={"label": "default"})).json()["snapshot_hash"]
    small_hash = (await researcher.post("/api/gyms/helpdesk/snapshots", json={"label": "small", "seed_id": "small"})).json()["snapshot_hash"]
    assert finished["initial_state_hash"] == small_hash != default_hash

    # The seed is in use: it cannot be deleted until the task is gone.
    listing = (await viewer.get("/api/gyms/helpdesk/seeds")).json()
    assert {seed["id"]: seed["task_count"] for seed in listing["items"]} == {PACKAGE_SEED: 0, "small": 1}
    assert (await viewer.get("/api/gyms/helpdesk/seeds/small")).json()["task_ids"] == [task["id"]]
    assert (await researcher.delete("/api/gyms/helpdesk/seeds/small")).status_code == 403
    blocked = await admin.delete("/api/gyms/helpdesk/seeds/small")
    assert blocked.status_code == 409 and blocked.json()["error"]["details"]["task_ids"] == [task["id"]]
    assert (await admin.delete(f"/api/gyms/helpdesk/seeds/{PACKAGE_SEED}")).status_code == 409  # shipped with the gym
    removed = await researcher.delete(f"/api/tasks/{task['id']}")  # archived, because a run references it
    assert removed.status_code == 200 and removed.json()["archived"] is True, removed.text
    deleted = await admin.delete("/api/gyms/helpdesk/seeds/small")
    assert deleted.status_code == 200 and deleted.json()["deleted"] is True
    assert (await viewer.get("/api/gyms/helpdesk/seeds/small")).status_code == 404
    assert not list((platform.settings.data_dir / "gym_seeds" / "helpdesk").glob("small.*"))

    audit = (await admin.get("/api/audit", params={"action": "gym.seed"})).json()["items"]
    assert {entry["action"] for entry in audit} == {"gym.seed_uploaded", "gym.seed_deleted"}


async def test_files_that_do_not_fit_the_schema_are_rejected(researcher, viewer, platform):
    cases = {
        "unknown table": b"INSERT INTO invoices (id) VALUES (1);\n",
        "schema change": b"CREATE TABLE extra (id INTEGER);\nINSERT INTO extra VALUES (1);\n",
        "dropping a table": b"DROP TABLE tickets;\n",
        "attaching a file": b"ATTACH DATABASE 'other.db' AS other;\n",
        "broken foreign key": b"INSERT INTO tickets (id, subject) VALUES ('T-1', 'x');\n",
        "no rows": b"-- nothing to load\n",
        "not a database": bytes(range(256)) * 8,
    }
    for label, content in cases.items():
        check = await researcher.post("/api/gyms/helpdesk/seeds/check", files={"file": ("bad.sql", content, "text/plain")})
        assert check.status_code == 200, (label, check.text)
        assert check.json()["compatible"] is False and check.json()["problems"], label
        assert not any("candidate" in problem for problem in check.json()["problems"]), label  # no internal names in messages
        rejected = await _upload(researcher, content, seed_id="bad")
        assert rejected.status_code == 422, (label, rejected.text)
        error = rejected.json()["error"]
        assert error["details"]["problems"] and "does not fit" in error["message"], label
    assert (await _upload(researcher, _sql_dump(_template(platform)).encode(), seed_id="not a valid id!")).status_code == 422
    assert (await _upload(researcher, b"x", seed_id="ok", initial_time="yesterday")).status_code == 422
    assert (await _upload(researcher, b"x", seed_id="ok", acting_user_ref="nobody")).status_code == 422
    assert len((await viewer.get("/api/gyms/helpdesk/seeds")).json()["items"]) == 1
    assert not (platform.settings.data_dir / "gym_seeds" / "helpdesk").exists() or not list((platform.settings.data_dir / "gym_seeds" / "helpdesk").glob("bad.*"))
    assert not list(platform.settings.uploads_dir.glob("seed-*"))  # temporary upload files are always removed


async def test_a_sqlite_file_is_a_seed_database_too(researcher, viewer, platform, tmp_path):
    copy = tmp_path / "branch.sqlite"
    shutil.copyfile(_template(platform), copy)
    conn = sqlite3.connect(copy)
    conn.execute("UPDATE customers SET name = 'Branch Office Customer' WHERE id = (SELECT MIN(id) FROM customers)")
    conn.execute("CREATE TABLE scratch_notes (id INTEGER PRIMARY KEY, note TEXT)")  # not part of the gym: ignored
    conn.execute("INSERT INTO scratch_notes (note) VALUES ('left over')")
    conn.commit()
    conn.close()

    created = await _upload(
        researcher, copy.read_bytes(), filename="branch.db", name="Branch office", initial_time="2026-03-01T08:30:00Z", acting_user_ref="support_agents:agent_001"
    )
    assert created.status_code == 201, created.text
    seed = created.json()
    assert seed["id"] == "Branch_office" and seed["kind"] == "sqlite" and seed["source"]["file_name"] == "branch.db"
    assert seed["template"]["total_rows"] == 3988 and seed["template"]["principal"]["user_id"] == "agent_001"
    assert seed["template"]["initial_time"].startswith("2026-03-01T08:30:00")
    assert any("scratch_notes" in note for note in seed["check"]["notes"])

    renamed = (await researcher.post("/api/gyms/helpdesk/database/query", params={"seed_id": seed["id"]}, json={"sql": "SELECT COUNT(*) FROM customers WHERE name = 'Branch Office Customer'"})).json()
    assert renamed["rows"] == [[1]]
    tables = {table["name"] for table in (await viewer.get(f"/api/gyms/helpdesk/seeds/{seed['id']}")).json()["template"]["schema"]["tables"]}
    assert "scratch_notes" not in tables and "customers" in tables

    # Episodes on this database start at its own time and act as its own user.
    env = (await researcher.post("/envs", json={"gym_id": "helpdesk", "initial_state": {"type": "seed_database", "seed_id": seed["id"]}})).json()
    assert env["episode"]["principal"]["user_id"] == "agent_001" and env["episode"]["current_time"].startswith("2026-03-01T08:30:00")


# ------------------------------------------------------------------------------------- default and reset
async def test_choose_the_default_seed_database(researcher, viewer, admin, platform):
    await _small_seed(researcher, platform)
    assert (await researcher.put("/api/gyms/helpdesk/default-seed", json={"seed_id": "small"})).status_code == 403
    assert (await admin.put("/api/gyms/helpdesk/default-seed", json={"seed_id": "nope"})).status_code == 404
    changed = await admin.put("/api/gyms/helpdesk/default-seed", json={"seed_id": "small"})
    assert changed.status_code == 200
    assert changed.json() == {"gym_id": "helpdesk", "default_seed_id": "small", "package_default_seed_id": PACKAGE_SEED, "tasks_queued_for_validation": 10}

    listing = (await viewer.get("/api/gyms/helpdesk/seeds")).json()
    assert listing["default_seed_id"] == "small" and {seed["id"]: seed["default"] for seed in listing["items"]} == {PACKAGE_SEED: False, "small": True}
    # "The gym's default database" now means the uploaded one - for browsing and for new environments.
    assert (await viewer.get("/api/gyms/helpdesk/database")).json()["seed_id"] == "small"
    env_id = (await researcher.post("/envs", json={"gym_id": "helpdesk"})).json()["instance"]["id"]
    articles = (await researcher.post(f"/envs/{env_id}/step", json={"tool_name": "search_kb_articles", "arguments": {"query": "refund"}})).json()
    assert articles["observation"]["data"]["data"]["articles"] == []
    # The package's own seed stays available by name.
    assert (await viewer.get("/api/gyms/helpdesk/database", params={"seed_id": PACKAGE_SEED})).json()["total_rows"] == 3988

    back = await admin.put("/api/gyms/helpdesk/default-seed", json={"seed_id": None})
    assert back.status_code == 200 and back.json()["default_seed_id"] == PACKAGE_SEED
    assert (await viewer.get("/api/gyms/helpdesk/database")).json()["total_rows"] == 3988

    # An admin may upload and make default in one step; deleting the default falls back to the package's own.
    dump = _sql_dump(_template(platform), skip=("kb_articles",)).encode()
    second = await _upload(admin, dump, seed_id="second", make_default="true")
    assert second.status_code == 201 and second.json()["default"] is True
    assert (await viewer.get("/api/gyms/helpdesk/seeds")).json()["default_seed_id"] == "second"
    assert (await admin.delete("/api/gyms/helpdesk/seeds/second")).json()["was_default"] is True
    assert (await viewer.get("/api/gyms/helpdesk/seeds")).json()["default_seed_id"] == PACKAGE_SEED
    audit = (await admin.get("/api/audit", params={"action": "gym.default_seed_changed"})).json()["items"]
    assert len(audit) == 2
    await drain(platform, timeout=900)  # the re-validations queued by the changes above


async def test_tasks_on_the_default_database_are_validated_again_when_the_default_changes(researcher, viewer, admin, platform):
    """A proof made on one database says nothing about another one."""

    async def states() -> dict[str, str]:
        tasks = (await viewer.get("/api/tasks", params={"page_size": 50})).json()["items"]
        return {task["id"]: task["validation_status"] for task in tasks}

    assert set((await states()).values()) == {"validated"}
    # A copy of the easy task that names the package's own database: the change below is none of its business.
    copy = (await researcher.post(f"/api/tasks/{EASY_TASK}/duplicate")).json()
    definition = {**copy["definition"], "initial_state": {"type": "seed_database", "seed_id": PACKAGE_SEED}}
    saved = await researcher.put(f"/api/tasks/{copy['id']}", json={"definition": definition})
    assert saved.status_code == 200, saved.text
    assert (await researcher.post(f"/api/tasks/{copy['id']}/validate")).status_code in (200, 202)
    await drain(platform, timeout=300)
    assert (await states())[copy["id"]] == "validated"

    # A Tool Explorer session opened while the package's own database is the default.
    session = (await researcher.post("/envs", json={"gym_id": "helpdesk"})).json()
    started_on = session["episode"]["initial_snapshot_hash"]
    assert session["episode"]["initial_state"] == {"type": "seed_database", "seed_id": PACKAGE_SEED}

    # The helpdesk without its knowledge base becomes the default.
    await _small_seed(researcher, platform)
    changed = (await admin.put("/api/gyms/helpdesk/default-seed", json={"seed_id": "small"})).json()
    assert changed["tasks_queued_for_validation"] == 10
    waiting = await states()
    assert waiting[copy["id"]] == "validated" and "validated" not in {status for task_id, status in waiting.items() if task_id != copy["id"]}
    task = (await viewer.get(f"/api/tasks/{EASY_TASK}")).json()
    assert task["validation_stale"] is True and task["validation_pending"] is True

    await drain(platform, timeout=900)
    on_small = await states()
    assert on_small[EASY_TASK] == "validated" and on_small[copy["id"]] == "validated"
    unsolvable = sorted(task_id for task_id, status in on_small.items() if status == "invalid")
    # One task has to send the link from an existing knowledge-base article, and this database has no articles:
    # it cannot be solved here, and says so. Every other task was proven again on the new data.
    assert unsolvable == ["helpdesk.medium_password_reset_reply"], on_small
    assert sorted(status for task_id, status in on_small.items() if task_id not in unsolvable) == ["validated"] * 10
    report = (await viewer.get(f"/api/tasks/{unsolvable[0]}")).json()["validation_report"]
    assert report["valid"] is False and report["validated_on"]["seed"].startswith("small:")
    assert [check["id"] for check in report["checks"] if check["status"] == "fail"][:1] == ["solvable"]

    # Resetting the session opened earlier returns it to the data it started from, not to the new default...
    again = (await researcher.post(f"/envs/{session['instance']['id']}/reset", json={})).json()
    assert again["episode"]["initial_snapshot_hash"] == started_on
    # ...unless the reset names a starting state: "the gym's default" now means the small office.
    moved = (await researcher.post(f"/envs/{session['instance']['id']}/reset", json={"initial_state": {"type": "gym_default"}})).json()
    assert moved["episode"]["initial_snapshot_hash"] != started_on
    assert moved["episode"]["initial_state"] == {"type": "seed_database", "seed_id": "small"}

    # Back on the package's own database: the verdicts reached on the other data do not count here either.
    back = (await admin.put("/api/gyms/helpdesk/default-seed", json={"seed_id": None})).json()
    assert back["tasks_queued_for_validation"] == 10
    await drain(platform, timeout=900)
    assert set((await states()).values()) == {"validated"}
    assert (await viewer.get(f"/api/tasks/{EASY_TASK}")).json()["validation_report"]["validated_on"] == {"seed": f"{PACKAGE_SEED}:package"}


async def test_a_plain_reset_returns_a_session_to_its_own_starting_state(researcher, admin, platform):
    """Reset means "as this session started": the same seed database or snapshot, the same seed number."""
    await _small_seed(researcher, platform)
    oracle = (await researcher.get(f"/api/tasks/{EASY_TASK}")).json()["definition"]["oracle_solution"]

    async def reset(env_id: str, **body):
        return await researcher.post(f"/envs/{env_id}/reset", json=body)

    on_default = (await researcher.post("/envs", json={"gym_id": "helpdesk"})).json()
    on_small = (await researcher.post("/envs", json={"gym_id": "helpdesk", "seed": 7, "initial_state": {"type": "seed_database", "seed_id": "small"}})).json()
    env_id, start = on_small["instance"]["id"], on_small["episode"]["initial_snapshot_hash"]
    assert start != on_default["episode"]["initial_snapshot_hash"]
    assert on_small["episode"]["initial_state"] == {"type": "seed_database", "seed_id": "small"} and on_small["episode"]["seed"] == 7

    for action in oracle:
        assert (await researcher.post(f"/envs/{env_id}/step", json=action)).status_code == 200
    midway = (await researcher.post(f"/envs/{env_id}/snapshot", json={"label": "after the oracle"})).json()["snapshot_hash"]
    assert midway != start

    plain = (await reset(env_id)).json()["episode"]
    assert plain["initial_snapshot_hash"] == start and plain["seed"] == 7 and plain["step_index"] == 0
    assert (await researcher.post(f"/envs/{env_id}/snapshot")).json()["snapshot_hash"] == start
    # Whatever the reset does name wins, and what it does not name stays.
    other_seed = (await reset(env_id, seed=3)).json()["episode"]
    assert other_seed["seed"] == 3 and other_seed["initial_state"] == {"type": "seed_database", "seed_id": "small"}

    # A session opened from a snapshot goes back to that snapshot.
    from_snapshot = (await researcher.post("/envs", json={"gym_id": "helpdesk", "initial_state": {"type": "snapshot", "snapshot_id": midway}})).json()
    snapshot_env = from_snapshot["instance"]["id"]
    assert from_snapshot["episode"]["initial_snapshot_hash"] == midway
    assert (await researcher.post(f"/envs/{snapshot_env}/step", json=oracle[-1])).status_code == 200
    assert (await reset(snapshot_env)).json()["episode"]["initial_snapshot_hash"] == midway

    # When the seed database a session started from is gone, the reset says so instead of quietly using other data.
    assert (await admin.delete("/api/gyms/helpdesk/seeds/small")).status_code == 200
    gone = await reset(env_id)
    assert gone.status_code == 422 and "cannot be reset to its starting state" in gone.json()["error"]["message"], gone.text
    chosen = await reset(env_id, initial_state={"type": "gym_default"})
    assert chosen.status_code == 200 and chosen.json()["episode"]["initial_snapshot_hash"] == on_default["episode"]["initial_snapshot_hash"]


async def test_reset_one_seed_database_or_all_of_them(researcher, admin, platform):
    await _small_seed(researcher, platform)
    package = platform.registry.get("helpdesk")
    small = platform.envs.template_path(package, "small")
    default = platform.envs.template_path(package)

    def damage(path: Path) -> None:
        conn = sqlite3.connect(path)
        conn.execute("DELETE FROM ticket_tags")
        conn.commit()
        conn.close()

    async def tags(seed_id: str) -> int:
        result = await researcher.post("/api/gyms/helpdesk/database/query", params={"seed_id": seed_id}, json={"sql": "SELECT COUNT(*) FROM ticket_tags"})
        return result.json()["rows"][0][0]

    expected = await tags("small")
    assert expected > 0
    # An environment created before the reset keeps working on its private copy.
    env_id = (await researcher.post("/envs", json={"gym_id": "helpdesk", "initial_state": {"type": "seed_database", "seed_id": "small"}})).json()["instance"]["id"]

    damage(small)
    assert await tags("small") == 0
    assert (await researcher.post("/api/gyms/helpdesk/seeds/small/reset")).status_code == 403
    assert (await admin.post("/api/gyms/helpdesk/seeds/nope/reset")).status_code == 404
    reset = await admin.post("/api/gyms/helpdesk/seeds/small/reset")
    assert reset.status_code == 200, reset.text
    assert reset.json()["seed_id"] == "small" and reset.json()["failed"] == 0 and reset.json()["rows"] > 0
    assert await tags("small") == expected

    damage(small)
    damage(default)
    everything = await admin.post("/api/gyms/helpdesk/seeds/reset")
    assert everything.status_code == 200, everything.text
    assert [entry["seed_id"] for entry in everything.json()["seeds"]] == [PACKAGE_SEED, "small"] and everything.json()["failed"] == 0
    assert await tags("small") == expected and await tags(PACKAGE_SEED) == expected

    # The older endpoint resets the default seed, one named seed, or all of them.
    damage(small)
    assert (await admin.post("/api/gyms/helpdesk/database/reset")).json()["seed_id"] == PACKAGE_SEED
    assert await tags("small") == 0
    assert (await admin.post("/api/gyms/helpdesk/database/reset", params={"seed_id": "small"})).json()["seed_id"] == "small"
    assert await tags("small") == expected
    assert len((await admin.post("/api/gyms/helpdesk/database/reset", params={"all_seeds": True})).json()["seeds"]) == 2

    step = await researcher.post(f"/envs/{env_id}/step", json={"tool_name": "list_groups", "arguments": {}})
    assert step.status_code == 200 and step.json()["info"]["tool_status"] == "ok"
    audit = (await admin.get("/api/audit", params={"action": "gym.template_reset"})).json()["items"]
    assert len(audit) == 5 and {"small"} in [set(entry["detail"]["seeds"]) for entry in audit]


# --------------------------------------------------------------------------------------------- tool tests
async def test_run_tool_tests_against_a_seed_database(researcher, viewer, admin, platform):
    overview = (await viewer.get("/api/gyms/helpdesk/tool-tests")).json()
    assert overview["cases"] == 125 and len(overview["tools"]) == 20 and overview["untested_tools"] == []
    assert overview["seeds"] == [{"seed_id": PACKAGE_SEED, "seed_name": overview["seeds"][0]["seed_name"], "default": True, "last": None}]
    assert (await viewer.post("/api/gyms/helpdesk/tool-tests", json={})).status_code == 403
    assert (await researcher.post("/api/gyms/helpdesk/tool-tests", json={"tools": ["no_such_tool"]})).status_code == 422
    assert (await researcher.post("/api/gyms/helpdesk/tool-tests", json={"seed_id": "nope"})).status_code == 404
    assert (await researcher.post("/api/gyms/helpdesk/tool-tests", json={"case_ids": ["no_such_case"]})).status_code == 422

    # One tool: quick, and it does not replace the stored "last full run".
    partial = await researcher.post("/api/gyms/helpdesk/tool-tests", json={"tools": ["get_ticket", "set_ticket_priority"]})
    assert partial.status_code == 200, partial.text
    result = partial.json()
    (report,) = result["reports"]
    assert result["ok"] is True and report["seed_id"] == PACKAGE_SEED and report["filtered"] is True
    assert {entry["tool"] for entry in report["tools"]} == {"get_ticket", "set_ticket_priority"} and all(entry["status"] == "passed" for entry in report["tools"])
    assert report["totals"]["failed"] == 0 and report["totals"]["passed"] == report["totals"]["cases"] == len(report["cases"]) > 5
    case = report["cases"][0]
    assert {"id", "tool", "passed", "problems", "outcome", "duration_ms"} <= set(case)
    assert (await viewer.get("/api/gyms/helpdesk/tool-tests")).json()["seeds"][0]["last"] is None
    assert (await viewer.get("/api/gyms/helpdesk/tool-tests/report")).json()["report"] is None

    # Every case: the report is kept and shown as "last tested".
    full = await researcher.post("/api/gyms/helpdesk/tool-tests", json={})
    assert full.status_code == 200, full.text
    totals = full.json()["totals"]
    assert full.json()["ok"] is True and totals == {"cases": 125, "passed": 125, "failed": 0, "skipped": 0, "databases": 1, "databases_passed": 1}
    last = (await viewer.get("/api/gyms/helpdesk/tool-tests")).json()["seeds"][0]["last"]
    assert last["ok"] is True and last["totals"]["tools_passed"] == 20 and last["ran_by"] == "researcher@example.test" and last["filtered"] is False
    stored = (await viewer.get("/api/gyms/helpdesk/tool-tests/report", params={"seed_id": PACKAGE_SEED})).json()["report"]
    assert len(stored["cases"]) == 125 and stored["ran_at"] == last["ran_at"]

    # Testing never leaves instances behind and never changes the seed database.
    assert not [info for info in platform.envs.list_instances() if info.kind == "validation"]
    assert (await viewer.get("/api/gyms/helpdesk/database")).json()["total_rows"] == 3988
    audit = (await admin.get("/api/audit", params={"action": "gym.tools_tested"})).json()["items"]
    assert len(audit) == 2 and audit[0]["detail"]["passed"] in (125, result["totals"]["passed"])


async def test_tool_tests_report_honestly_on_other_data(researcher, platform):
    """Cases written for the shipped data may fail on an uploaded seed: the report says which and why."""
    await _small_seed(researcher, platform)
    both = await researcher.post("/api/gyms/helpdesk/tool-tests", json={"all_seeds": True, "tools": ["search_kb_articles", "get_kb_article", "list_groups"]})
    assert both.status_code == 200, both.text
    result = both.json()
    reports = {report["seed_id"]: report for report in result["reports"]}
    assert set(reports) == {PACKAGE_SEED, "small"} and reports[PACKAGE_SEED]["ok"] is True
    small = reports["small"]
    assert small["totals"]["cases"] == reports[PACKAGE_SEED]["totals"]["cases"]
    assert small["totals"]["passed"] + small["totals"]["failed"] + small["totals"]["skipped"] == small["totals"]["cases"]
    # The knowledge base is empty in this seed, so cases that expect articles cannot pass on it.
    assert small["ok"] is False and small["totals"]["failed"] > 0
    failed = [case for case in small["cases"] if not case["passed"]]
    assert failed and all(case["problems"] for case in failed) and {case["tool"] for case in failed} <= {"search_kb_articles", "get_kb_article"}
    assert result["ok"] is False and result["totals"]["databases"] == 2 and result["totals"]["databases_passed"] == 1
