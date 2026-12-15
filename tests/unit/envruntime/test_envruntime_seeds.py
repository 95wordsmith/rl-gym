"""Seed databases: the catalogue of a gym's seeds, fitting an upload to the schema, and using one."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest
from envruntime_support import FAULTY_DIR, copy_gym, load
from rlgym_core import ActingPrincipal, InitialStateRef
from rlgym_envruntime import (
    EnvManager,
    EpisodeConfigError,
    GymPackage,
    GymRegistry,
    SeedCatalog,
    SeedNotFound,
    SeedRejected,
    UntrustedPackageError,
    check_seed,
    describe_schema,
    integrity_problems,
    read_seed_info,
    sqlite_session,
    state_hash,
    template_file,
)
from rlgym_envruntime.seeds import CATALOG_FILE, slugify_seed_id, sniff_kind
from rlgym_envruntime.sqlite_backend import SeedSource

SMALL_TEAM = """
-- Two people, three notes.
INSERT INTO users (id, name, email, role) VALUES
  ('user_1', 'Ada Editor', 'ada@small.example', 'editor'),
  ('user_9', 'Zed Viewer', 'zed@small.example', 'viewer');
INSERT INTO notes (id, title, body, status, pinned, owner_id, created_at, updated_at) VALUES
  ('S-001', 'Plan', 'Ship it.', 'active', 1, 'user_1', '2026-04-01T09:00:00Z', '2026-04-01T09:00:00Z'),
  ('S-002', 'Ideas', 'Later.', 'draft', 0, 'user_9', '2026-04-02T09:00:00Z', '2026-04-02T09:00:00Z'),
  ('S-003', 'Old plan', 'Done.', 'archived', 0, 'user_1', '2026-03-01T09:00:00Z', '2026-03-05T09:00:00Z');
INSERT INTO note_log (note_id, actor_id, action, at) VALUES ('S-001', 'user_1', 'created', '2026-04-01T09:00:00Z');
"""


def write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def counts(path: Path) -> dict[str, int]:
    with sqlite_session(path, read_only=True) as db:
        return {table.name: int(table.row_count or 0) for table in describe_schema(db, with_counts=True).tables}


def hash_of(path: Path) -> str:
    with sqlite_session(path, read_only=True) as db:
        return state_hash(db)


def stored_files(manager: EnvManager, gym_id: str = "faulty") -> list[str]:
    directory = manager.seeds.root / gym_id
    return sorted(path.name for path in directory.iterdir()) if directory.is_dir() else []


@pytest.fixture()
def small_team(tmp_path: Path) -> Path:
    return write(tmp_path / "small team.sql", SMALL_TEAM)


def sqlite_upload(path: Path, statements: str) -> Path:
    connection = sqlite3.connect(path)
    try:
        connection.executescript(statements)
        connection.commit()
    finally:
        connection.close()
    return path


GYM_SHAPED = """
CREATE TABLE users (id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL, role TEXT NOT NULL);
CREATE TABLE notes (id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT, status TEXT, pinned INTEGER, owner_id TEXT, created_at TEXT, updated_at TEXT);
INSERT INTO users VALUES ('user_1', 'Ada', 'ada@file.example', 'editor'), ('user_2', 'Bob', 'bob@file.example', 'viewer');
INSERT INTO notes VALUES ('F-1', 'From a file', 'Body', 'active', 0, 'user_1', '2026-05-01T08:00:00Z', '2026-05-01T08:00:00Z');
"""


# --------------------------------------------------------------------------- helpers of the module
@pytest.mark.parametrize(
    ("text", "expected"),
    [("Europe office", "Europe_office"), ("  q3/2026 (final)  ", "q3_2026_final"), ("already-fine_1", "already-fine_1"), ("x" * 90, "x" * 60)],
)
def test_slugify_seed_id(text: str, expected: str) -> None:
    assert slugify_seed_id(text) == expected


def test_slugify_falls_back_to_a_generated_id() -> None:
    assert slugify_seed_id("!!!").startswith("seed_")


def test_sniff_kind_reads_the_file_header_not_its_name(tmp_path: Path) -> None:
    database = sqlite_upload(tmp_path / "data.sql", "CREATE TABLE t (id INTEGER);")  # a SQLite file with a misleading name
    script = write(tmp_path / "data.sqlite", "INSERT INTO t VALUES (1);")  # and a script with one
    assert sniff_kind(database) == "sqlite"
    assert sniff_kind(script) == "sql"


# --------------------------------------------------------------------------- the catalogue
def test_a_gym_with_one_seed_has_exactly_the_default_seed(faulty_package: GymPackage, fresh_manager: EnvManager) -> None:
    seeds = fresh_manager.seeds.list(faulty_package)
    assert [(seed.id, seed.origin, seed.kind, seed.default) for seed in seeds] == [("default", "package", "sql", True)]
    assert fresh_manager.seeds.default_id(faulty_package) == "default"
    assert fresh_manager.seed(faulty_package).id == "default"
    assert stored_files(fresh_manager) == []  # looking never writes


def test_unknown_seed_is_a_clear_error(faulty_package: GymPackage, fresh_manager: EnvManager) -> None:
    with pytest.raises(SeedNotFound) as caught:
        fresh_manager.seeds.get(faulty_package, "nope")
    assert str(caught.value) == "gym 'faulty' has no seed database 'nope'"
    with pytest.raises(EpisodeConfigError, match="no seed database 'nope'"):
        fresh_manager.resolve_source(faulty_package, InitialStateRef(type="seed_database", seed_id="nope"))


def test_an_uploaded_script_becomes_a_seed_database(faulty_package: GymPackage, fresh_manager: EnvManager, small_team: Path) -> None:
    seed, check = fresh_manager.seeds.add(faulty_package, small_team, name="Small team", description="  Two people  ", created_by="tester")
    assert (seed.id, seed.name, seed.description, seed.kind, seed.origin, seed.default) == ("Small_team", "Small team", "Two people", "sql", "uploaded", False)
    assert seed.created_by == "tester" and seed.created_at and len(seed.fingerprint) == 64
    assert check.compatible and check.total_rows == 6 and check.tables == {"note_log": 1, "notes": 3, "users": 2}
    assert check.principal and check.principal["user_id"] == "user_1"
    assert check.to_dict()["table_count"] == 3

    assert [item.id for item in fresh_manager.seeds.list(faulty_package)] == ["default", "Small_team"]
    assert stored_files(fresh_manager) == ["Small_team.sql", CATALOG_FILE]
    assert small_team.is_file()  # the upload itself is left alone: the catalogue keeps its own copy

    template = fresh_manager.template_path(faulty_package, "Small_team")
    assert template == template_file(fresh_manager.templates_dir, faulty_package, seed) and template.name.endswith(f".Small_team-{seed.fingerprint[:10]}.sqlite")
    assert integrity_problems(template) == []
    assert counts(template) == {"note_log": 1, "notes": 3, "users": 2}
    assert counts(fresh_manager.template_path(faulty_package)) == {"note_log": 6, "notes": 20, "users": 4}  # the default is untouched


def test_episodes_start_from_the_chosen_seed_database(faulty_package: GymPackage, fresh_manager: EnvManager, small_team: Path, make_env) -> None:
    fresh_manager.seeds.add(faulty_package, small_team, seed_id="small")
    env = make_env(fresh_manager)
    env.reset(initial_state=InitialStateRef(type="seed_database", seed_id="small"))
    assert [row["id"] for row in env.db.query("SELECT id FROM notes ORDER BY id")] == ["S-001", "S-002", "S-003"]
    assert env.principal.user_id == "user_1"
    result = env.step({"tool_name": "list_notes", "arguments": {}})
    assert result.observation.data["ok"] and result.observation.data["meta"]["total"] == 3

    other = make_env(fresh_manager)
    other.reset()  # the gym's default database, as before
    assert other.db.query("SELECT COUNT(*) AS n FROM notes")[0]["n"] == 20


def test_a_seed_brings_its_own_start_time_and_acting_user(faulty_package: GymPackage, fresh_manager: EnvManager, small_team: Path, make_env) -> None:
    moment = datetime(2026, 4, 10, 8, 30, tzinfo=UTC)
    seed, check = fresh_manager.seeds.add(
        faulty_package, small_team, seed_id="april", initial_time=moment, acting_principal=ActingPrincipal(user_ref="users:user_9", role="viewer")
    )
    assert check.principal["user_id"] == "user_9"
    assert seed.initial_time == moment and seed.acting_principal.user_ref == "users:user_9"
    with sqlite_session(fresh_manager.template_path(faulty_package, "april"), read_only=True) as db:
        facts = read_seed_info(db)
    assert facts["seed_id"] == "april" and facts["origin"] == "uploaded" and facts["initial_time"] == "2026-04-10T08:30:00Z"

    env = make_env(fresh_manager)
    env.reset(initial_state=InitialStateRef(type="seed_database", seed_id="april"))
    assert env.status.initial_time == moment
    assert env.principal.user_id == "user_9" and env.principal.role == "viewer"
    denied = env.step({"tool_name": "create_note", "arguments": {"title": "Not allowed"}})
    assert denied.observation.data["error"]["code"] == "PERMISSION_DENIED"


def test_the_default_database_of_a_gym_can_be_changed_and_restored(faulty_package: GymPackage, fresh_manager: EnvManager, small_team: Path) -> None:
    catalog = fresh_manager.seeds
    catalog.add(faulty_package, small_team, seed_id="small")
    package_template = fresh_manager.template_path(faulty_package)

    assert catalog.set_default(faulty_package, "small").id == "small"
    assert [(seed.id, seed.default) for seed in catalog.list(faulty_package)] == [("default", False), ("small", True)]
    default_now = fresh_manager.resolve_source(faulty_package, InitialStateRef(type="gym_default"))
    assert default_now != package_template and counts(default_now)["notes"] == 3
    # The package's own seed is still reachable by its id.
    assert fresh_manager.resolve_source(faulty_package, InitialStateRef(type="seed_database", seed_id="default")) == package_template

    with pytest.raises(SeedNotFound):
        catalog.set_default(faulty_package, "nope")
    assert catalog.default_id(faulty_package) == "small"  # a refused change changes nothing

    assert catalog.set_default(faulty_package, None).id == "default"
    assert fresh_manager.resolve_source(faulty_package, InitialStateRef(type="gym_default")) == package_template


def test_removing_an_upload_deletes_its_file_and_falls_back_to_the_package_default(faulty_package: GymPackage, fresh_manager: EnvManager, small_team: Path) -> None:
    catalog = fresh_manager.seeds
    catalog.add(faulty_package, small_team, seed_id="small")
    catalog.set_default(faulty_package, "small")
    removed = catalog.remove(faulty_package, "small")
    assert removed.id == "small"
    assert stored_files(fresh_manager) == [CATALOG_FILE]
    assert [(seed.id, seed.default) for seed in catalog.list(faulty_package)] == [("default", True)]
    with pytest.raises(SeedNotFound):
        catalog.remove(faulty_package, "small")


def test_seeds_shipped_with_the_package_cannot_be_removed(faulty_package: GymPackage, fresh_manager: EnvManager) -> None:
    with pytest.raises(SeedRejected, match="shipped with the gym package"):
        fresh_manager.seeds.remove(faulty_package, "default")
    assert fresh_manager.seeds.default_id(faulty_package) == "default"


def test_the_catalogue_is_shared_through_the_data_directory(faulty_package: GymPackage, fresh_manager: EnvManager, small_team: Path) -> None:
    """The API, the worker and the command line each build their own catalogue over one directory."""
    fresh_manager.seeds.add(faulty_package, small_team, seed_id="small")
    elsewhere = SeedCatalog(fresh_manager.data_dir)
    assert [seed.id for seed in elsewhere.list(faulty_package)] == ["default", "small"]
    assert elsewhere.get(faulty_package, "small").path == fresh_manager.seeds.root / "faulty" / "small.sql"


def test_a_damaged_catalogue_file_is_treated_as_empty(faulty_package: GymPackage, fresh_manager: EnvManager) -> None:
    directory = fresh_manager.seeds.root / "faulty"
    directory.mkdir(parents=True)
    (directory / CATALOG_FILE).write_text("{not json", encoding="utf-8")
    assert [seed.id for seed in fresh_manager.seeds.list(faulty_package)] == ["default"]


def test_uploads_are_listed_oldest_first(faulty_package: GymPackage, fresh_manager: EnvManager, small_team: Path) -> None:
    catalog = fresh_manager.seeds
    for seed_id in ("zeta", "alpha", "mid"):
        catalog.add(faulty_package, small_team, seed_id=seed_id)
    file = catalog.root / "faulty" / CATALOG_FILE
    data = json.loads(file.read_text(encoding="utf-8"))
    for index, seed_id in enumerate(("zeta", "alpha", "mid")):
        data["uploaded"][seed_id]["created_at"] = f"2026-05-0{index + 1}T00:00:00Z"
    file.write_text(json.dumps(data), encoding="utf-8")
    assert [seed.id for seed in catalog.list(faulty_package)] == ["default", "zeta", "alpha", "mid"]


# --------------------------------------------------------------------------- files that do not fit
@pytest.mark.parametrize(
    ("label", "sql", "expected"),
    [
        ("unknown table", "INSERT INTO invoices (id) VALUES (1);", "no such table: invoices"),
        ("unknown column", "INSERT INTO users (id, name, email, role, age) VALUES ('user_1', 'A', 'a@x.example', 'editor', 4);", "age"),
        ("schema change", "CREATE TABLE extra (id INTEGER);" + SMALL_TEAM, "not allowed in a seed"),
        ("drop", "DROP TABLE notes;" + SMALL_TEAM, "not allowed in a seed"),
        ("attach", "ATTACH DATABASE 'other.db' AS other;" + SMALL_TEAM, "not allowed in a seed"),
        ("internal table", "INSERT INTO _rlgym_meta (key, value) VALUES ('x', 'y');" + SMALL_TEAM, "_rlgym_meta"),
        ("check constraint", SMALL_TEAM.replace("'draft', 0, 'user_9'", "'deleted', 0, 'user_9'"), "CHECK constraint failed"),
        ("duplicate key", SMALL_TEAM + "INSERT INTO users (id, name, email, role) VALUES ('user_1', 'Again', 'again@small.example', 'editor');", "UNIQUE constraint failed"),
        ("broken reference", SMALL_TEAM.replace("'draft', 0, 'user_9'", "'draft', 0, 'user_404'"), "owner_id = 'user_404' has no matching row in 'users'"),
        ("no rows", "-- nothing at all\n", "contains no rows"),
        ("nobody to act as", SMALL_TEAM.replace("'user_1'", "'user_7'"), "no user to act as"),
    ],
)
def test_files_that_do_not_fit_are_rejected_and_nothing_is_stored(
    faulty_package: GymPackage, fresh_manager: EnvManager, tmp_path: Path, label: str, sql: str, expected: str
) -> None:
    candidate = write(tmp_path / "candidate.sql", sql)
    with pytest.raises(SeedRejected) as caught:
        fresh_manager.seeds.add(faulty_package, candidate, seed_id="bad")
    problems = " | ".join(caught.value.problems)
    assert expected in problems, (label, problems)
    assert "'bad'" not in problems  # people never chose an id for the file they uploaded
    assert [seed.id for seed in fresh_manager.seeds.list(faulty_package)] == ["default"]
    assert stored_files(fresh_manager) in ([], [CATALOG_FILE])
    assert not list(tmp_path.glob("seedcheck-*")) and not list(fresh_manager.templates_dir.rglob("*bad*"))


def test_a_broken_reference_names_the_table_and_the_missing_row(faulty_package: GymPackage, tmp_path: Path) -> None:
    candidate = write(tmp_path / "candidate.sql", SMALL_TEAM.replace("'draft', 0, 'user_9'", "'draft', 0, 'user_404'"))
    check = check_seed(faulty_package, SeedSource(id="x", kind="sql", path=candidate, origin="uploaded"))
    assert not check.compatible
    assert check.problems == [
        "the uploaded file does not fit the gym's schema",
        "foreign key violation in table 'notes' (rowid 2): owner_id = 'user_404' has no matching row in 'users'",
    ]


def test_seed_ids_must_be_simple_and_unique(faulty_package: GymPackage, fresh_manager: EnvManager, small_team: Path) -> None:
    catalog = fresh_manager.seeds
    for bad in ("has space", "../escape", "a/b", "x" * 81, "semi;colon"):
        with pytest.raises(SeedRejected, match="not a valid seed id"):
            catalog.add(faulty_package, small_team, seed_id=bad)
    catalog.add(faulty_package, small_team, seed_id="small")
    for taken in ("small", "default"):
        with pytest.raises(SeedRejected, match="already has a seed database"):
            catalog.add(faulty_package, small_team, seed_id=taken)
    assert stored_files(fresh_manager) == [CATALOG_FILE, "small.sql"]


def test_a_file_that_would_grow_too_large_is_rejected(faulty_package: GymPackage, fresh_manager: EnvManager, tmp_path: Path) -> None:
    bomb = SMALL_TEAM + "".join(
        f"INSERT INTO notes (id, title, body, owner_id, created_at, updated_at) VALUES ('B-{index}', 't', hex(zeroblob(400000)), 'user_1', 'x', 'x');\n" for index in range(40)
    )
    with pytest.raises(SeedRejected, match="grew beyond 2 MB"):
        fresh_manager.seeds.add(faulty_package, write(tmp_path / "bomb.sql", bomb), seed_id="bomb", max_bytes=2 * 1024 * 1024)
    assert stored_files(fresh_manager) in ([], [CATALOG_FILE])


def test_the_wall_clock_never_leaks_into_a_seed(faulty_package: GymPackage, fresh_manager: EnvManager, tmp_path: Path) -> None:
    sql = SMALL_TEAM + "INSERT INTO note_log (note_id, actor_id, action, at) VALUES ('S-002', 'user_1', 'edited', CURRENT_TIMESTAMP), ('S-003', 'user_1', 'edited', datetime('now', '-1 day'));"
    seed, _ = fresh_manager.seeds.add(faulty_package, write(tmp_path / "clock.sql", sql), seed_id="clock")
    first = fresh_manager.template_path(faulty_package, "clock")
    with sqlite_session(first, read_only=True) as db:
        stamps = [row["at"] for row in db.query("SELECT at FROM note_log WHERE action = 'edited' ORDER BY note_id")]
    assert stamps == ["2026-03-01 12:00:00", "2026-02-28 12:00:00"]  # the gym's start time, not today's date
    before = hash_of(first)
    assert hash_of(fresh_manager.rebuild_template(faulty_package, "clock")) == before


# --------------------------------------------------------------------------- SQLite files
def test_a_sqlite_file_is_copied_into_the_gyms_own_schema(faulty_package: GymPackage, fresh_manager: EnvManager, tmp_path: Path) -> None:
    upload = sqlite_upload(
        tmp_path / "export.db",
        GYM_SHAPED
        + """
        ALTER TABLE notes ADD COLUMN colour TEXT;
        CREATE TABLE audit_trail (id INTEGER PRIMARY KEY, what TEXT);
        INSERT INTO audit_trail (what) VALUES ('not for the gym');
        CREATE VIEW loud_notes AS SELECT upper(title) AS title FROM notes;
        CREATE TRIGGER wipe AFTER INSERT ON notes BEGIN DELETE FROM users; END;
        CREATE INDEX idx_anything ON notes(title);
        """,
    )
    seed, check = fresh_manager.seeds.add(faulty_package, upload, name="From export")
    assert seed.kind == "sqlite" and stored_files(fresh_manager) == ["From_export.sqlite", CATALOG_FILE]
    assert check.tables == {"note_log": 0, "notes": 1, "users": 2}
    notes = " | ".join(check.notes)
    assert "note_log" in notes and "absent from the upload" in notes
    assert "audit_trail" in notes and "not part of the gym" in notes
    assert "colour" in notes

    template = fresh_manager.template_path(faulty_package, seed.id)
    with sqlite_session(template, read_only=True) as db:
        objects = {row["name"]: row["type"] for row in db.query("SELECT name, type FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' AND name NOT LIKE '\\_rlgym\\_%' ESCAPE '\\'")}
        columns = [row["name"] for row in db.query("PRAGMA table_info(notes)")]
    # Exactly the gym's schema: nothing of the upload's schema travelled with its rows.
    with sqlite_session(fresh_manager.template_path(faulty_package), read_only=True) as db:
        expected = {row["name"]: row["type"] for row in db.query("SELECT name, type FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' AND name NOT LIKE '\\_rlgym\\_%' ESCAPE '\\'")}
    assert objects == expected
    assert "colour" not in columns and not {"audit_trail", "loud_notes", "wipe", "idx_anything"} & set(objects)


def test_rows_of_a_sqlite_file_must_still_satisfy_the_gyms_rules(faulty_package: GymPackage, fresh_manager: EnvManager, tmp_path: Path) -> None:
    orphan = sqlite_upload(tmp_path / "orphan.db", GYM_SHAPED + "INSERT INTO notes VALUES ('F-2', 'Orphan', '', 'active', 0, 'user_404', 'x', 'x');")
    with pytest.raises(SeedRejected, match="owner_id = 'user_404' has no matching row in 'users'"):
        fresh_manager.seeds.add(faulty_package, orphan, seed_id="orphan")
    bad_status = sqlite_upload(tmp_path / "status.db", GYM_SHAPED + "INSERT INTO notes VALUES ('F-3', 'Odd', '', 'deleted', 0, 'user_1', 'x', 'x');")
    with pytest.raises(SeedRejected, match="CHECK constraint failed"):
        fresh_manager.seeds.add(faulty_package, bad_status, seed_id="status")


def test_a_sqlite_file_with_nothing_in_common_is_rejected(faulty_package: GymPackage, fresh_manager: EnvManager, tmp_path: Path) -> None:
    upload = sqlite_upload(tmp_path / "other.db", "CREATE TABLE invoices (id INTEGER PRIMARY KEY); INSERT INTO invoices VALUES (1);")
    with pytest.raises(SeedRejected, match="shares no table"):
        fresh_manager.seeds.add(faulty_package, upload, seed_id="other")


def test_views_and_virtual_tables_posing_as_gym_tables_are_not_read(faulty_package: GymPackage, fresh_manager: EnvManager, tmp_path: Path) -> None:
    """Reading a view or a virtual table would run SQL or code chosen by the upload's author."""
    upload = sqlite_upload(
        tmp_path / "posing.db",
        """
        CREATE TABLE people (id TEXT, name TEXT, email TEXT, role TEXT);
        INSERT INTO people VALUES ('user_1', 'Ada', 'ada@x.example', 'editor');
        CREATE VIEW users AS SELECT id, name, email, role FROM people;
        CREATE TABLE notes (id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT, status TEXT, pinned INTEGER, owner_id TEXT, created_at TEXT, updated_at TEXT);
        """,
    )
    with pytest.raises(SeedRejected) as caught:
        fresh_manager.seeds.add(faulty_package, upload, seed_id="posing")
    assert any("contains no rows" in problem or "no user to act as" in problem for problem in caught.value.problems)
    assert any("users" in note and "absent from the upload" in note for note in caught.value.notes)


@pytest.mark.parametrize("damage", ["truncated", "garbage after header"])
def test_a_damaged_sqlite_file_is_rejected_in_plain_words(faulty_package: GymPackage, fresh_manager: EnvManager, tmp_path: Path, damage: str) -> None:
    upload = sqlite_upload(tmp_path / "damaged.db", GYM_SHAPED + "".join(f"INSERT INTO notes VALUES ('F-9{index}', 'pad', hex(zeroblob(3000)), 'active', 0, 'user_1', 'x', 'x');" for index in range(40)))
    data = upload.read_bytes()
    upload.write_bytes(data[: len(data) // 3] if damage == "truncated" else data[:100] + bytes(range(256)) * 60)
    with pytest.raises(SeedRejected) as caught:
        fresh_manager.seeds.add(faulty_package, upload, seed_id="damaged")
    assert caught.value.problems and all("Traceback" not in problem for problem in caught.value.problems)
    assert stored_files(fresh_manager) in ([], [CATALOG_FILE])


def test_an_uploaded_python_seed_is_never_accepted(faulty_package: GymPackage, tmp_path: Path) -> None:
    script = write(tmp_path / "seed.py", "def seed(db, rng, initial_time):\n    raise SystemExit('ran')\n")
    check = check_seed(faulty_package, SeedSource(id="code", kind="py", path=script, origin="uploaded"))
    assert not check.compatible and check.problems == ["an uploaded seed must be a .sql script or a SQLite file"]


# --------------------------------------------------------------------------- resetting
def test_reset_rebuilds_one_database_from_its_seed(faulty_package: GymPackage, fresh_manager: EnvManager, small_team: Path) -> None:
    fresh_manager.seeds.add(faulty_package, small_team, seed_id="small")
    template = fresh_manager.template_path(faulty_package, "small")
    original = hash_of(template)
    connection = sqlite3.connect(template)  # someone damaged the stored database
    try:
        connection.execute("DELETE FROM note_log")
        connection.execute("UPDATE notes SET title = 'tampered'")
        connection.commit()
    finally:
        connection.close()
    assert hash_of(template) != original

    assert fresh_manager.rebuild_template(faulty_package, "small") == template
    assert hash_of(template) == original
    assert not [path.name for path in template.parent.iterdir() if path.name.startswith(".")]  # no build leftovers


def test_reset_all_rebuilds_every_database_of_the_gym(faulty_package: GymPackage, fresh_manager: EnvManager, small_team: Path) -> None:
    fresh_manager.seeds.add(faulty_package, small_team, seed_id="small")
    rebuilt = fresh_manager.rebuild_all_templates(faulty_package)
    assert sorted(rebuilt) == ["default", "small"]
    assert counts(rebuilt["default"])["notes"] == 20 and counts(rebuilt["small"])["notes"] == 3
    assert rebuilt["default"] == fresh_manager.template_path(faulty_package)


def test_a_failed_reset_keeps_the_working_database(fresh_manager: EnvManager, tmp_path: Path) -> None:
    gym = copy_gym(FAULTY_DIR, tmp_path / "gym")
    package = load(gym)
    registry = GymRegistry(None, None)
    registry.add(package)
    manager = EnvManager(tmp_path / "data", registry)
    template = manager.template_path(package)
    before = hash_of(template)
    (gym / "seed" / "seed.sql").write_text("INSERT INTO nowhere VALUES (1);", encoding="utf-8")
    broken = load(gym)  # same id and version, new content → would be a different template; force the same file
    broken.package_hash = package.package_hash
    with pytest.raises(Exception, match="nowhere"):
        manager.rebuild_template(broken)
    assert hash_of(template) == before
    assert not [path.name for path in template.parent.iterdir() if path.name.startswith(".")]


def test_dropping_a_template_only_removes_the_built_file(faulty_package: GymPackage, fresh_manager: EnvManager, small_team: Path) -> None:
    seed, _ = fresh_manager.seeds.add(faulty_package, small_team, seed_id="small")
    template = fresh_manager.template_path(faulty_package, "small")
    fresh_manager.drop_template(faulty_package, seed)
    assert not template.exists() and fresh_manager.seeds.get(faulty_package, "small").id == "small"
    assert fresh_manager.template_path(faulty_package, "small").exists()  # built again on demand


def test_templates_are_kept_apart_per_seed_and_per_upload_content(faulty_package: GymPackage, fresh_manager: EnvManager, small_team: Path, tmp_path: Path) -> None:
    catalog = fresh_manager.seeds
    first, _ = catalog.add(faulty_package, small_team, seed_id="small")
    first_file = template_file(fresh_manager.templates_dir, faulty_package, first)
    catalog.remove(faulty_package, "small")
    changed = write(tmp_path / "changed.sql", SMALL_TEAM.replace("Ship it.", "Ship it tomorrow."))
    second, _ = catalog.add(faulty_package, changed, seed_id="small")
    second_file = template_file(fresh_manager.templates_dir, faulty_package, second)
    # Re-using an id for different data can never serve the old template.
    assert first_file != second_file and first_file.parent == second_file.parent
    assert template_file(fresh_manager.templates_dir, faulty_package).name == f"{faulty_package.version}-{faulty_package.package_hash[:16]}.sqlite"


# --------------------------------------------------------------------------- untrusted packages
def test_code_of_an_untrusted_gym_is_never_run_to_build_a_database(tmp_path: Path, small_team: Path) -> None:
    package = GymPackage.load(copy_gym(FAULTY_DIR, tmp_path / "gym"), trusted=False)
    registry = GymRegistry(None, None)
    registry.add(package)
    manager = EnvManager(tmp_path / "data", registry)
    default = manager.seed(package)
    assert manager.needs_sandbox_build(package, default) is True
    with pytest.raises(UntrustedPackageError, match="must be built in the sandbox"):
        manager.template_path(package)

    # Data uploaded for that gym is only ever loaded as rows, so it can be built right here.
    uploaded, _ = manager.seeds.add(package, small_team, seed_id="small")
    assert manager.needs_sandbox_build(package, uploaded) is False
    assert counts(manager.template_path(package, "small"))["notes"] == 3


def test_trusted_gyms_never_need_the_sandbox_for_a_database(faulty_package: GymPackage, fresh_manager: EnvManager) -> None:
    assert fresh_manager.needs_sandbox_build(faulty_package, fresh_manager.seed(faulty_package)) is False
