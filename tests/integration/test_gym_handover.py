"""A gym as one file to hand to somebody outside: database, schema, tools, description (D-111)."""

from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path

import httpx
from rlgym_envruntime import GymPackage
from rlgym_platform.gym_mgmt import handover

REPO = Path(__file__).resolve().parents[2]


def _open(response: httpx.Response) -> zipfile.ZipFile:
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/zip"
    return zipfile.ZipFile(io.BytesIO(response.content))


async def test_a_gym_is_downloaded_with_its_database_schema_and_tools(researcher: httpx.AsyncClient, viewer: httpx.AsyncClient, admin: httpx.AsyncClient, tmp_path: Path):
    # Reading the pages is not enough to take the data away.
    assert (await viewer.get("/api/gyms/helpdesk/handover")).status_code == 403
    assert (await researcher.get("/api/gyms/helpdesk/handover", params={"parts": "database,everything"})).status_code == 422
    assert (await researcher.get("/api/gyms/helpdesk/handover", params={"seed_id": "no-such-seed"})).status_code == 404
    assert (await researcher.get("/api/gyms/no-such-gym/handover")).status_code == 404

    response = await researcher.get("/api/gyms/helpdesk/handover")
    archive = _open(response)
    assert response.headers["content-disposition"].endswith('-handover.zip"') and "helpdesk-" in response.headers["content-disposition"]
    names = set(archive.namelist())
    manifest = json.loads(archive.read("manifest.json"))
    seed = manifest["database"]["seed_id"]
    assert {"README.md", "manifest.json", f"database/{seed}.sqlite", "database/schema.sql", "database/schema.json", "tools/tools.json", "tools/TOOLS.md"} <= names
    assert manifest["kind"] == "rlgym.handover" and manifest["gym"]["id"] == "helpdesk" and manifest["parts"] == ["database", "schema", "tools", "docs"]
    # Every file is listed with its size and fingerprint.
    listed = {item["path"]: item for item in manifest["files"]}
    assert set(listed) == names - {"README.md", "manifest.json"}
    for path, item in listed.items():
        data = archive.read(path)
        assert (len(data), hashlib.sha256(data).hexdigest()) == (item["bytes"], item["sha256"]), path

    # The database opens and holds what the platform's browser shows.
    shown = (await viewer.get("/api/gyms/helpdesk/database")).json()
    counts = {table["name"]: table["row_count"] for table in shown["schema"]["tables"]}
    file = tmp_path / "handed-over.sqlite"
    file.write_bytes(archive.read(f"database/{seed}.sqlite"))
    with closing(sqlite3.connect(file)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        for table, rows in counts.items():
            assert db.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0] == rows, table
        assert db.execute("SELECT priority FROM tickets WHERE id = 'T-1042'").fetchone() is not None
    assert manifest["database"]["total_rows"] == sum(counts.values()) and manifest["database"]["blanked"] == []
    # The schema file recreates the same tables in an empty database.
    with closing(sqlite3.connect(":memory:")) as empty:
        empty.executescript(archive.read("database/schema.sql").decode())
        assert set(counts) <= {row[0] for row in empty.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {table["name"] for table in json.loads(archive.read("database/schema.json"))["tables"]} == set(counts)

    # The tools are the ones the platform offers, with their schemas.
    tools = json.loads(archive.read("tools/tools.json"))
    offered = (await viewer.get("/api/gyms/helpdesk/tools")).json()["items"]
    assert [tool["name"] for tool in tools] == [tool["name"] for tool in offered] and manifest["tools"] == len(offered)
    priority = next(tool for tool in tools if tool["name"] == "set_ticket_priority")
    assert priority["input_schema"]["properties"]["priority"] and priority["read_only"] is False
    assert "## `set_ticket_priority`" in archive.read("tools/TOOLS.md").decode()
    readme = archive.read("README.md").decode()
    assert "hand-over package" in readme and "golden solutions" in readme and f"database/{seed}.sqlite" in readme
    assert archive.read("gym/system_message.md").strip()

    # Only what was asked for is packed.
    only_tools = _open(await researcher.get("/api/gyms/helpdesk/handover", params={"parts": "tools"}))
    assert set(only_tools.namelist()) == {"README.md", "manifest.json", "tools/tools.json", "tools/TOOLS.md"}
    assert "database" not in json.loads(only_tools.read("manifest.json"))

    # The exact file, private columns included, is for administrators; every download is in the audit log.
    assert (await researcher.get("/api/gyms/helpdesk/handover", params={"secrets": "kept"})).status_code == 403
    exact = await admin.get("/api/gyms/helpdesk/handover", params={"secrets": "kept", "parts": "database"})
    assert json.loads(_open(exact).read("manifest.json"))["database"]["secrets"] == "kept" and exact.headers["content-disposition"].endswith('-handover-exact.zip"')
    logged = (await admin.get("/api/audit", params={"action": "gym.handover.download"})).json()["items"]
    assert len(logged) == 3 and {entry["detail"]["private_columns"] for entry in logged} == {"hidden", "kept"}


def test_private_columns_are_blanked_in_the_copy_and_nowhere_else(tmp_path: Path):
    source = tmp_path / "source.sqlite"
    with closing(sqlite3.connect(source)) as db:
        db.executescript(
            """
            CREATE TABLE users (id TEXT PRIMARY KEY, name TEXT NOT NULL, static_token TEXT NOT NULL UNIQUE, password_hash TEXT, pin INTEGER, changes INTEGER NOT NULL DEFAULT 0);
            CREATE TRIGGER users_changed AFTER UPDATE ON users BEGIN UPDATE users SET changes = changes + 1 WHERE id = NEW.id AND OLD.changes = NEW.changes; END;
            CREATE TABLE notes (id INTEGER PRIMARY KEY, text TEXT);
            INSERT INTO users VALUES ('u1', 'Ada', 'tok-SECRET-aaaaaaaaaaaaaaaa', 'hash-SECRET-1', 4711, 0), ('u2', 'Bo', 'tok-SECRET-bbbbbbbbbbbbbbbb', NULL, NULL, 0);
            INSERT INTO notes VALUES (1, 'kept as it is');
            """
        )
        db.commit()
    before = source.read_bytes()
    copy = tmp_path / "copy.sqlite"
    handover._copy(source, copy)
    done = handover._blank(copy, {"Users": ["static_token", "PASSWORD_HASH", "pin", "no_such_column"], "no_such_table": ["x"]})

    assert source.read_bytes() == before  # the platform's own file is untouched
    assert {(item["table"], item["column"], item["rows"]) for item in done} == {("users", "static_token", 2), ("users", "password_hash", 1), ("users", "pin", 1)}
    with closing(sqlite3.connect(copy)) as db:
        rows = db.execute("SELECT id, name, static_token, password_hash, pin, changes FROM users ORDER BY id").fetchall()
        # Unique and NOT NULL still hold, empty stays empty, and the trigger did not run but is still there.
        assert rows == [("u1", "Ada", "hidden-1", "hidden-1", None, 0), ("u2", "Bo", "hidden-2", None, None, 0)]
        assert db.execute("SELECT text FROM notes").fetchone() == ("kept as it is",)
        assert db.execute("SELECT count(*) FROM sqlite_master WHERE type = 'trigger' AND name = 'users_changed'").fetchone()[0] == 1
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    # The old values are not left behind in the file.
    assert b"SECRET" not in copy.read_bytes()
    assert "CREATE TRIGGER users_changed" in handover._ddl(copy)


def test_imported_gyms_declare_their_private_columns():
    assert handover.private_columns(GymPackage.load(REPO / "packages" / "gyms" / "helpdesk")) == {}
    doordash = handover.private_columns(GymPackage.load(REPO / "packages" / "gyms" / "doordash"))
    assert {"password_hash", "static_token"} <= set(doordash["users"]) and doordash["payment_methods"] == ["payment_token"]
