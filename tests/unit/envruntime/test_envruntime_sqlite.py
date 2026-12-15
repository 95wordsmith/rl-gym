"""SQLite backend: connections, copies, integrity checks and template building (spec §5)."""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

import pytest
from envruntime_support import FAULTY_DIR, copy_gym, load, read_json, write_json
from rlgym_envruntime import (
    GymPackageError,
    backup_database,
    build_template,
    copy_database,
    describe_schema,
    ensure_template,
    integrity_problems,
    open_sqlite,
    sqlite_session,
    state_hash,
)
from rlgym_sdk import ReadOnlyDatabaseError
from sqlalchemy.exc import DBAPIError, IntegrityError, OperationalError


@pytest.fixture(scope="session")
def template(faulty_package, tmp_path_factory) -> Path:
    return build_template(faulty_package, tmp_path_factory.mktemp("sqlite-template") / "faulty.sqlite")


@pytest.fixture()
def db_file(template, tmp_path) -> Path:
    dest = tmp_path / "state.sqlite"
    copy_database(template, dest)
    return dest


@pytest.fixture()
def gym_copy(tmp_path) -> Path:
    return copy_gym(FAULTY_DIR, tmp_path / "gym")


def hash_of(path: Path) -> str:
    with sqlite_session(path, read_only=True) as db:
        return state_hash(db)


def column(db, sql: str) -> list:
    return [next(iter(row.values())) for row in db.query(sql)]


def leftovers(directory: Path) -> list[str]:
    return sorted(path.name for path in directory.iterdir() if path.name.startswith("."))


# --------------------------------------------------------------------------- connections
def test_open_requires_an_existing_file_unless_create_is_set(tmp_path):
    missing = tmp_path / "missing.sqlite"
    with pytest.raises(OperationalError, match="unable to open database file"):
        open_sqlite(missing)
    with pytest.raises(OperationalError, match="unable to open database file"):
        open_sqlite(missing, read_only=True)
    assert not missing.exists(), "a failed open must not create the file"
    handle = open_sqlite(missing, create=True)
    try:
        handle.db.execute("CREATE TABLE t (id INTEGER PRIMARY KEY)")
        handle.connection.commit()
    finally:
        handle.close()
    assert missing.is_file()


def test_handle_exposes_path_and_database(db_file):
    handle = open_sqlite(db_file)
    try:
        assert handle.path == db_file and handle.db.dialect == "sqlite"
        assert handle.db.scalar("SELECT COUNT(*) FROM notes") == 20
    finally:
        handle.close()


def test_closing_a_handle_releases_the_file(db_file):
    handle = open_sqlite(db_file)
    handle.db.insert("note_log", {"note_id": "N-001", "actor_id": "user_1", "action": "x", "at": "t"})
    handle.connection.commit()
    handle.close()
    db_file.unlink()  # would fail on Windows while a connection is open
    assert not db_file.exists()


def test_foreign_keys_are_enforced_on_every_connection(db_file):
    handle = open_sqlite(db_file)
    try:
        with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"):
            handle.db.insert("note_log", {"note_id": "N-001", "actor_id": "ghost", "action": "x", "at": "t"})
    finally:
        handle.close()


def test_read_only_handles_refuse_writes_through_sdk_and_raw_sql(db_file):
    before = hash_of(db_file)
    handle = open_sqlite(db_file, read_only=True)
    try:
        assert handle.db.read_only is True
        with pytest.raises(ReadOnlyDatabaseError):
            handle.db.insert("note_log", {"note_id": "N-001", "actor_id": "user_1", "action": "x", "at": "t"})
        with pytest.raises(DBAPIError, match="readonly"):
            handle.connection.exec_driver_sql("DELETE FROM notes")
        with pytest.raises(DBAPIError, match="readonly"):
            handle.connection.exec_driver_sql("CREATE TABLE sneaky (id INTEGER)")
        assert handle.db.scalar("SELECT COUNT(*) FROM notes") == 20
    finally:
        handle.close()
    assert hash_of(db_file) == before


def test_sqlite_session_commits_on_success(db_file):
    with sqlite_session(db_file) as db:
        db.insert("note_log", {"note_id": "N-001", "actor_id": "user_1", "action": "committed", "at": "t"})
    with sqlite_session(db_file, read_only=True) as db:
        assert db.scalar("SELECT COUNT(*) FROM note_log WHERE action = 'committed'") == 1


def test_sqlite_session_discards_work_when_the_block_raises(db_file):
    with pytest.raises(RuntimeError, match="boom"):
        with sqlite_session(db_file) as db:
            db.insert("note_log", {"note_id": "N-001", "actor_id": "user_1", "action": "lost", "at": "t"})
            raise RuntimeError("boom")
    with sqlite_session(db_file, read_only=True) as db:
        assert db.scalar("SELECT COUNT(*) FROM note_log WHERE action = 'lost'") == 0


def test_statement_timeout_interrupts_a_runaway_query(db_file):
    runaway = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c WHERE x < 500000000) SELECT COUNT(*) FROM c"
    handle = open_sqlite(db_file, read_only=True)
    try:
        handle.set_timeout(0.05)
        with pytest.raises(OperationalError, match="interrupted"):
            handle.db.scalar(runaway)
        handle.set_timeout(None)
        assert handle.db.scalar("SELECT COUNT(*) FROM notes") == 20, "the connection stays usable"
        handle.set_timeout(30)
        assert handle.db.scalar("SELECT COUNT(*) FROM users") == 4
    finally:
        handle.close()


# --------------------------------------------------------------------------- copies
def test_copy_database_creates_parents_and_leaves_no_temp_files(template, tmp_path):
    dest = tmp_path / "a" / "b" / "copy.sqlite"
    copy_database(template, dest)
    assert dest.read_bytes() == template.read_bytes()
    assert [path.name for path in dest.parent.iterdir()] == ["copy.sqlite"]


def test_copy_database_replaces_an_existing_file(template, db_file):
    with sqlite_session(db_file) as db:
        db.delete("note_log", {"note_id": "N-001"})
    assert hash_of(db_file) != hash_of(template)
    copy_database(template, db_file)
    assert hash_of(db_file) == hash_of(template)
    assert leftovers(db_file.parent) == []


def test_copies_are_independent_of_their_source(template, db_file):
    before = template.read_bytes()
    with sqlite_session(db_file) as db:
        db.update("notes", {"title": "changed"}, {"id": "N-001"})
    assert template.read_bytes() == before


def test_backup_of_a_live_database_contains_committed_work_only(db_file, tmp_path):
    writer = open_sqlite(db_file)
    try:
        writer.db.insert("note_log", {"note_id": "N-001", "actor_id": "user_1", "action": "committed", "at": "t"})
        writer.connection.commit()
        writer.db.insert("note_log", {"note_id": "N-001", "actor_id": "user_1", "action": "pending", "at": "t"})
        backup = tmp_path / "nested" / "backup.sqlite"
        backup_database(db_file, backup)
        writer.connection.commit()
    finally:
        writer.close()
    with sqlite_session(backup, read_only=True) as db:
        assert column(db, "SELECT action FROM note_log WHERE action IN ('committed', 'pending') ORDER BY action") == ["committed"]
    assert integrity_problems(backup) == []


# --------------------------------------------------------------------------- integrity
def test_sound_database_has_no_integrity_problems(template):
    assert integrity_problems(template) == []


def test_missing_file_is_reported(tmp_path):
    problems = integrity_problems(tmp_path / "nope.sqlite")
    assert problems == ["not a readable SQLite database: unable to open database file"]


@pytest.mark.parametrize("content", [b"this is not a database at all, just text " * 40, b"\x00" * 5000, b"SQLite format 3\x00" + b"\xff" * 5000], ids=["text", "zeros", "fake-header"])
def test_file_that_is_not_a_database_is_reported(tmp_path, content):
    path = tmp_path / "junk.sqlite"
    path.write_bytes(content)
    problems = integrity_problems(path)
    assert problems and all(isinstance(problem, str) and problem for problem in problems)
    assert problems[0].startswith(("integrity check failed: ", "integrity_check: "))


def test_corrupted_pages_are_reported(template, tmp_path):
    path = tmp_path / "corrupt.sqlite"
    data = bytearray(template.read_bytes())
    assert len(data) > 12288, "the template spans several pages"
    data[4096 + 8 : 4096 + 3000] = b"\xa5" * (3000 - 8)  # trash most of page 2
    path.write_bytes(bytes(data))
    problems = integrity_problems(path)
    assert problems, "a damaged b-tree page must be noticed"
    assert all(problem.startswith(("integrity_check: ", "integrity check failed: ")) for problem in problems)
    assert len(problems) <= 11


def test_truncated_file_is_reported(template, tmp_path):
    path = tmp_path / "truncated.sqlite"
    path.write_bytes(template.read_bytes()[:6000])
    assert integrity_problems(path) != []


def test_foreign_key_violations_are_listed(db_file):
    raw = sqlite3.connect(db_file)
    raw.execute("INSERT INTO notes (id, title, owner_id, created_at, updated_at) VALUES ('N-900', 'orphan', 'ghost', 't', 't')")
    raw.commit()
    raw.close()
    problems = integrity_problems(db_file)
    assert len(problems) == 1
    assert problems[0].startswith("foreign key violation in table 'notes' (rowid ")
    assert problems[0].endswith("): owner_id = 'ghost' has no matching row in 'users'")


def test_many_foreign_key_violations_are_capped(db_file):
    raw = sqlite3.connect(db_file)
    raw.executemany("INSERT INTO note_log (note_id, actor_id, action, at) VALUES ('N-001', ?, 'x', 't')", [(f"ghost_{i}",) for i in range(14)])
    raw.commit()
    raw.close()
    problems = integrity_problems(db_file)
    assert len(problems) == 11
    assert all(problem.startswith("foreign key violation in table 'note_log'") for problem in problems[:10])
    assert problems[10] == "… and 4 more foreign key violations"


def test_integrity_check_does_not_modify_or_lock_the_file(db_file):
    before = db_file.read_bytes()
    assert integrity_problems(db_file) == []
    assert db_file.read_bytes() == before
    db_file.unlink()


# --------------------------------------------------------------------------- template building
def test_template_contains_schema_seed_and_internal_tables(template):
    with sqlite_session(template, read_only=True) as db:
        assert db.table_names() == ["note_log", "notes", "users"]
        assert db.table_names(include_internal=True) == ["_rlgym_meta", "_rlgym_seed", "_rlgym_sequences", "_rlgym_steps", "note_log", "notes", "users"]
        counts = {table.name: table.row_count for table in describe_schema(db, include_internal=True, with_counts=True).tables}
    assert counts == {"_rlgym_meta": 0, "_rlgym_seed": 5, "_rlgym_sequences": 0, "_rlgym_steps": 0, "note_log": 6, "notes": 20, "users": 4}
    assert integrity_problems(template) == []


def test_template_build_is_deterministic(faulty_package, template, tmp_path):
    again = build_template(faulty_package, tmp_path / "again.sqlite")
    elsewhere = build_template(load(copy_gym(FAULTY_DIR, tmp_path / "elsewhere")), tmp_path / "x" / "elsewhere.sqlite")
    assert hash_of(again) == hash_of(template) == hash_of(elsewhere)
    with sqlite_session(again, read_only=True) as one, sqlite_session(template, read_only=True) as two:
        assert describe_schema(one, include_internal=True, with_counts=True) == describe_schema(two, include_internal=True, with_counts=True)
        assert one.query("SELECT * FROM notes ORDER BY id") == two.query("SELECT * FROM notes ORDER BY id")


def test_template_build_returns_dest_and_cleans_up(faulty_package, tmp_path):
    dest = tmp_path / "deep" / "dir" / "t.sqlite"
    assert build_template(faulty_package, dest) == dest
    assert [path.name for path in dest.parent.iterdir()] == ["t.sqlite"]


def test_template_build_replaces_an_existing_template(faulty_package, tmp_path):
    dest = tmp_path / "t.sqlite"
    build_template(faulty_package, dest)
    with sqlite_session(dest) as db:
        db.delete("note_log", {"note_id": "N-001"})
    dirty = hash_of(dest)
    build_template(faulty_package, dest)
    assert hash_of(dest) != dirty


def build_problems(gym: Path, tmp_path: Path) -> list[str]:
    dest = tmp_path / "out" / "t.sqlite"
    with pytest.raises(GymPackageError) as caught:
        build_template(load(gym), dest)
    assert not dest.exists(), "a failed build must not leave a template behind"
    assert not dest.parent.exists() or list(dest.parent.iterdir()) == [], "…nor temporary files"
    return caught.value.problems


def test_schema_sql_error_is_a_package_error(gym_copy, tmp_path):
    (gym_copy / "database" / "schema.sql").write_text("CREATE TABLE users (id TEXT PRIMARY KEY;\n", encoding="utf-8")
    problems = build_problems(gym_copy, tmp_path)
    assert len(problems) == 1 and problems[0].startswith("database schema/seed SQL failed: ")


@pytest.mark.parametrize(
    ("statement", "reason"),
    [
        ("INSERT INTO notes (id, title, owner_id, created_at, updated_at) VALUES ('N-900', 't', 'ghost', 'a', 'b');", "FOREIGN KEY constraint failed"),
        ("INSERT INTO users (id, name, email, role) VALUES ('user_9', 'N', 'n@example.com', 'admin');", "CHECK constraint failed"),
        ("INSERT INTO users (id, name, email, role) VALUES ('user_1', 'Dup', 'dup@example.com', 'editor');", "UNIQUE constraint failed"),
        ("INSERT INTO no_such_table (id) VALUES (1);", "no such table"),
    ],
    ids=["foreign-key", "check", "unique", "unknown-table"],
)
def test_seed_that_violates_the_schema_is_a_package_error(gym_copy, tmp_path, statement, reason):
    seed = gym_copy / "seed" / "seed.sql"
    seed.write_text(seed.read_text(encoding="utf-8") + "\n" + statement + "\n", encoding="utf-8")
    problems = build_problems(gym_copy, tmp_path)
    assert len(problems) == 1 and problems[0].startswith("database schema/seed SQL failed: ") and reason in problems[0]


def test_missing_required_tables_are_named(gym_copy, tmp_path):
    manifest = read_json(gym_copy / "gym.json")
    manifest["database"]["required_tables"] += ["attachments", "tags"]
    write_json(gym_copy / "gym.json", manifest)
    assert build_problems(gym_copy, tmp_path) == ["required tables missing after schema+seed: attachments, tags"]


def test_package_without_a_seed_builds_an_empty_database(gym_copy, tmp_path):
    manifest = read_json(gym_copy / "gym.json")
    manifest["database"].pop("seed")
    write_json(gym_copy / "gym.json", manifest)
    dest = build_template(load(gym_copy), tmp_path / "empty.sqlite")
    with sqlite_session(dest, read_only=True) as db:
        assert db.scalar("SELECT COUNT(*) FROM notes") == 0 and db.has_table("_rlgym_sequences")


def test_migrations_run_in_order_between_schema_and_seed(gym_copy, tmp_path):
    migrations = gym_copy / "database" / "migrations"
    migrations.mkdir()
    (migrations / "001_tags.sql").write_text("CREATE TABLE tags (id INTEGER PRIMARY KEY, label TEXT NOT NULL);\n", encoding="utf-8")
    (migrations / "002_seed_tags.sql").write_text("INSERT INTO tags (label) VALUES ('from-migration');\n", encoding="utf-8")
    (migrations / "notes.txt").write_text("not a migration", encoding="utf-8")
    seed = gym_copy / "seed" / "seed.sql"
    seed.write_text(seed.read_text(encoding="utf-8") + "\nINSERT INTO tags (label) VALUES ('from-seed');\n", encoding="utf-8")
    manifest = read_json(gym_copy / "gym.json")
    manifest["database"]["migrations"] = "database/migrations/"
    manifest["database"]["required_tables"].append("tags")
    write_json(gym_copy / "gym.json", manifest)
    package = load(gym_copy)
    assert [path.name for path in package.migration_files()] == ["001_tags.sql", "002_seed_tags.sql"]
    dest = build_template(package, tmp_path / "migrated.sqlite")
    with sqlite_session(dest, read_only=True) as db:
        assert column(db, "SELECT label FROM tags ORDER BY id") == ["from-migration", "from-seed"]


def test_failing_migration_is_a_package_error(gym_copy, tmp_path):
    migrations = gym_copy / "database" / "migrations"
    migrations.mkdir()
    (migrations / "001_broken.sql").write_text("ALTER TABLE ghosts ADD COLUMN x TEXT;\n", encoding="utf-8")
    manifest = read_json(gym_copy / "gym.json")
    manifest["database"]["migrations"] = "database/migrations/"
    write_json(gym_copy / "gym.json", manifest)
    problems = build_problems(gym_copy, tmp_path)
    assert problems[0].startswith("database schema/seed SQL failed: ") and "ghosts" in problems[0]


# --------------------------------------------------------------------------- python seed generators
GENERATOR = '''
SEED = {seed}


def seed(db, rng, initial_time):
    db.insert("users", {{"id": "user_1", "name": "Ada", "email": "ada@example.com", "role": "editor"}})
    for index in range(1, 6):
        db.insert(
            "notes",
            {{
                "id": f"N-{{index:03d}}",
                "title": f"Generated {{rng.randint(0, 10**9)}}",
                "owner_id": "user_1",
                "created_at": initial_time.isoformat(),
                "updated_at": initial_time.isoformat(),
            }},
        )
'''


def use_generator(gym: Path, code: str) -> None:
    (gym / "seed" / "seed.py").write_text(code, encoding="utf-8")
    manifest = read_json(gym / "gym.json")
    manifest["database"]["seed"] = "seed/seed.py"
    write_json(gym / "gym.json", manifest)


def titles(path: Path) -> list[str]:
    with sqlite_session(path, read_only=True) as db:
        return column(db, "SELECT title FROM notes ORDER BY id")


def test_python_seed_generator_is_deterministic_and_seeded(tmp_path):
    builds = {}
    for name, seed in (("a", 11), ("b", 11), ("c", 12)):
        gym = copy_gym(FAULTY_DIR, tmp_path / name)
        use_generator(gym, GENERATOR.format(seed=seed))
        builds[name] = build_template(load(gym), tmp_path / f"{name}.sqlite")
    assert len(titles(builds["a"])) == 5
    assert titles(builds["a"]) == titles(builds["b"]) and hash_of(builds["a"]) == hash_of(builds["b"])
    assert titles(builds["a"]) != titles(builds["c"]), "SEED drives the generator's random source"
    with sqlite_session(builds["a"], read_only=True) as db:
        assert db.scalar("SELECT created_at FROM notes WHERE id = 'N-001'") == "2026-03-01T12:00:00+00:00"


def test_generator_without_a_seed_function_is_a_package_error(gym_copy, tmp_path):
    use_generator(gym_copy, "SEED = 1\n")
    assert build_problems(gym_copy, tmp_path) == ["seed/seed.py: must define seed(db, rng, initial_time)"]


def test_failing_generator_is_a_package_error_and_rolls_back(gym_copy, tmp_path):
    use_generator(gym_copy, GENERATOR.format(seed=1) + "    raise ValueError('generator exploded')\n")
    assert build_problems(gym_copy, tmp_path) == ["seed generator failed: ValueError: generator exploded"]


def test_generator_that_violates_integrity_is_rejected(gym_copy, tmp_path):
    code = (
        "def seed(db, rng, initial_time):\n"
        "    db.connection.exec_driver_sql('PRAGMA foreign_keys = OFF')\n"
        "    db.insert('note_log', {'note_id': 'N-1', 'actor_id': 'ghost', 'action': 'x', 'at': 't'})\n"
    )
    use_generator(gym_copy, code)
    assert build_problems(gym_copy, tmp_path) == [
        "seeded database failed integrity checks",
        "foreign key violation in table 'note_log' (rowid 1): actor_id = 'ghost' has no matching row in 'users'",
    ]


def test_postgresql_packages_are_not_built_with_the_sqlite_builder(gym_copy, tmp_path):
    manifest = read_json(gym_copy / "gym.json")
    manifest["database"]["engine"] = "postgresql"
    write_json(gym_copy / "gym.json", manifest)
    assert build_problems(gym_copy, tmp_path) == ["build_template(sqlite) called for engine 'postgresql'"]


# --------------------------------------------------------------------------- ensure_template
def test_ensure_template_is_keyed_by_package_hash(faulty_package, tmp_path):
    path = ensure_template(faulty_package, tmp_path)
    assert path == tmp_path / "faulty" / f"0.1.0-{faulty_package.package_hash[:16]}.sqlite"
    assert path.is_file() and hash_of(path)


def test_ensure_template_builds_only_once(faulty_package, tmp_path, monkeypatch):
    import rlgym_envruntime.sqlite_backend as backend

    calls: list[Path] = []
    real = backend.build_template

    def counting(package, dest):
        calls.append(dest)
        return real(package, dest)

    monkeypatch.setattr(backend, "build_template", counting)
    first = ensure_template(faulty_package, tmp_path)
    stamp = first.stat().st_mtime_ns
    assert ensure_template(faulty_package, tmp_path) == first
    assert len(calls) == 1 and first.stat().st_mtime_ns == stamp


def test_concurrent_callers_build_the_template_exactly_once(faulty_package, tmp_path, monkeypatch):
    import rlgym_envruntime.sqlite_backend as backend

    calls: list[Path] = []
    real = backend.build_template

    def counting(package, dest):
        calls.append(dest)
        return real(package, dest)

    monkeypatch.setattr(backend, "build_template", counting)
    barrier = threading.Barrier(8)
    results: list[Path] = []
    errors: list[BaseException] = []

    def worker():
        try:
            barrier.wait(timeout=30)
            results.append(ensure_template(faulty_package, tmp_path))
        except BaseException as exc:  # noqa: BLE001 - reported below
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert errors == [] and len(results) == 8 and len(set(results)) == 1
    assert len(calls) == 1
    assert integrity_problems(results[0]) == []


def test_a_changed_package_gets_its_own_template(faulty_package, gym_copy, tmp_path):
    seed = gym_copy / "seed" / "seed.sql"
    seed.write_text(seed.read_text(encoding="utf-8") + "\nDELETE FROM note_log;\n", encoding="utf-8")
    changed = load(gym_copy)
    original_path = ensure_template(faulty_package, tmp_path / "templates")
    changed_path = ensure_template(changed, tmp_path / "templates")
    assert original_path != changed_path and original_path.parent == changed_path.parent
    assert hash_of(original_path) != hash_of(changed_path)
    assert sorted(path.name for path in original_path.parent.iterdir()) == sorted([original_path.name, changed_path.name])
