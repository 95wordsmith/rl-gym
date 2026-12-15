"""Loading seed SQL: statement splitting, clock freezing and the data-only authorizer."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest
from rlgym_envruntime.seedsql import (
    LoadReport,
    SeedSqlError,
    freeze_time,
    insert_target,
    run_script,
    split_statements,
)

SCHEMA = """
CREATE TABLE users (id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE notes (id TEXT PRIMARY KEY, title TEXT NOT NULL, owner_id TEXT NOT NULL REFERENCES users(id), created_at TEXT);
CREATE TABLE _rlgym_meta (key TEXT PRIMARY KEY, value TEXT);
"""
MOMENT = datetime(2026, 3, 1, 12, 0, 0, tzinfo=UTC)


@pytest.fixture()
def connection():
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA)
    conn.commit()
    yield conn
    conn.close()


def count(conn: sqlite3.Connection, table: str) -> int:
    return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


# --------------------------------------------------------------------------- split_statements
def test_statements_are_split_with_their_line_numbers() -> None:
    sql = "INSERT INTO a VALUES (1);\n\n-- a comment line\nINSERT INTO b\n  VALUES (2);\n/* block\ncomment */ INSERT INTO c VALUES (3)"
    assert [(line, text.split()[2]) for line, text in split_statements(sql)] == [(1, "a"), (4, "b"), (7, "c")]


def test_semicolons_and_comment_markers_inside_strings_do_not_split() -> None:
    sql = "INSERT INTO a VALUES ('one; two -- three', 'it''s; fine');INSERT INTO b VALUES ('/* not a comment */');"
    statements = [text for _, text in split_statements(sql)]
    assert len(statements) == 2
    assert "'one; two -- three'" in statements[0] and "'it''s; fine'" in statements[0]
    assert "'/* not a comment */'" in statements[1]


def test_empty_statements_and_pure_comments_yield_nothing() -> None:
    assert list(split_statements(";;\n-- nothing here\n/* nor here */ ;")) == []


# --------------------------------------------------------------------------- insert_target
@pytest.mark.parametrize(
    ("statement", "expected"),
    [
        ("INSERT INTO notes (id, title) VALUES ('a', 'b')", ("notes", ["id", "title"])),
        ('insert or replace into "notes" ("id", "title") values (1, 2)', ("notes", ["id", "title"])),
        ("INSERT INTO `notes` VALUES (1, 2)", ("notes", None)),
        ("INSERT INTO [notes] ([id]) SELECT 1", ("notes", ["id"])),
        ("UPDATE notes SET title = 'x'", None),
        ("DELETE FROM notes", None),
    ],
)
def test_insert_target(statement: str, expected) -> None:
    assert insert_target(statement) == expected


# --------------------------------------------------------------------------- freeze_time
def test_clock_words_become_literals() -> None:
    frozen = freeze_time("INSERT INTO t VALUES (CURRENT_TIMESTAMP, current_date, CURRENT_TIME)", MOMENT)
    assert frozen == "INSERT INTO t VALUES ('2026-03-01 12:00:00', '2026-03-01', '12:00:00')"


def test_now_is_frozen_only_as_an_argument_of_a_date_function() -> None:
    sql = "INSERT INTO t VALUES (datetime('now', '-2 days'), strftime('%Y', 'now'), 'now', upper('now'))"
    frozen = freeze_time(sql, MOMENT)
    assert frozen == "INSERT INTO t VALUES (datetime('2026-03-01 12:00:00', '-2 days'), strftime('%Y', '2026-03-01 12:00:00'), 'now', upper('now'))"


def test_clock_words_inside_strings_and_identifiers_are_left_alone() -> None:
    sql = "INSERT INTO t (current_timestamp_note) VALUES ('CURRENT_TIMESTAMP is a keyword')"
    assert freeze_time(sql, MOMENT) == sql


def test_sql_without_clock_references_is_returned_unchanged() -> None:
    sql = "INSERT INTO t VALUES (1, 'plain')"
    assert freeze_time(sql, MOMENT) is sql


def test_a_naive_or_offset_moment_is_converted_to_utc() -> None:
    from datetime import timedelta, timezone

    plus_two = datetime(2026, 3, 1, 14, 0, 0, tzinfo=timezone(timedelta(hours=2)))
    assert freeze_time("SELECT CURRENT_TIMESTAMP", plus_two) == "SELECT '2026-03-01 12:00:00'"


def test_frozen_scripts_load_identically_twice(connection: sqlite3.Connection) -> None:
    sql = "INSERT INTO users VALUES ('u1', 'Ada'); INSERT INTO notes VALUES ('n1', 't', 'u1', datetime('now', '-1 day'));"
    assert run_script(connection, sql, restricted="data", freeze_at=MOMENT).ok
    assert connection.execute("SELECT created_at FROM notes").fetchone()[0] == "2026-02-28 12:00:00"


# --------------------------------------------------------------------------- run_script: data-only mode
def test_plain_inserts_updates_and_deletes_are_allowed(connection: sqlite3.Connection) -> None:
    sql = """
    PRAGMA foreign_keys = OFF;
    BEGIN TRANSACTION;
    INSERT INTO users (id, name) VALUES ('u1', 'Ada'), ('u2', 'Bob');
    INSERT INTO notes (id, title, owner_id) VALUES ('n1', 'Hello', 'u1');
    UPDATE notes SET title = upper(title) WHERE id = 'n1';
    DELETE FROM users WHERE id = 'u2';
    COMMIT;
    """
    report = run_script(connection, sql, restricted="data")
    assert isinstance(report, LoadReport) and report.ok and report.errors == []
    assert count(connection, "users") == 1
    assert connection.execute("SELECT title FROM notes").fetchone()[0] == "HELLO"


@pytest.mark.parametrize(
    "statement",
    [
        "CREATE TABLE extra (id INTEGER)",
        "DROP TABLE notes",
        "ALTER TABLE notes ADD COLUMN x TEXT",
        "CREATE INDEX idx_x ON notes(title)",
        "CREATE VIEW v AS SELECT * FROM notes",
        "CREATE TRIGGER trg AFTER INSERT ON notes BEGIN DELETE FROM users; END",
        "ATTACH DATABASE ':memory:' AS other",
        "PRAGMA writable_schema = ON",
        "PRAGMA journal_mode = DELETE",
        "INSERT INTO _rlgym_meta (key, value) VALUES ('a', 'b')",
        "DELETE FROM sqlite_master",
        "SELECT load_extension('evil')",
        "INSERT INTO users VALUES ('u9', writefile('x.txt', 'data'))",
        "VACUUM",
    ],
)
def test_data_mode_refuses_everything_but_rows_of_gym_tables(connection: sqlite3.Connection, statement: str) -> None:
    report = run_script(connection, f"INSERT INTO users VALUES ('u1', 'Ada');\n{statement};", restricted="data")
    assert not report.ok
    assert any("line 2" in error for error in report.errors), report.errors
    # The schema is exactly what it was: nothing was created, dropped or altered.
    names = {row[0] for row in connection.execute("SELECT name FROM sqlite_master")}
    assert names >= {"users", "notes", "_rlgym_meta"} and not names & {"extra", "idx_x", "v", "trg"}
    assert count(connection, "_rlgym_meta") == 0


def test_refusals_are_explained_in_plain_words(connection: sqlite3.Connection) -> None:
    report = run_script(connection, "CREATE TABLE extra (id INTEGER);", restricted="data")
    assert report.errors == ["line 1: this statement is not allowed in a seed (schema changes, ATTACH, PRAGMA, unsafe functions)"]


def test_schema_mode_allows_ddl_but_not_attach_or_unsafe_functions(connection: sqlite3.Connection) -> None:
    assert run_script(connection, "CREATE TABLE extra (id INTEGER); CREATE INDEX idx_e ON extra(id); INSERT INTO extra VALUES (1);", restricted="schema").ok
    assert count(connection, "extra") == 1
    for statement in ("ATTACH DATABASE ':memory:' AS other", "SELECT load_extension('evil')", "PRAGMA writable_schema = ON"):
        assert not run_script(connection, statement + ";", restricted="schema").ok


def test_trusted_package_sql_is_not_restricted(connection: sqlite3.Connection) -> None:
    assert run_script(connection, "CREATE TABLE extra (id INTEGER); INSERT INTO _rlgym_meta VALUES ('k', 'v');").ok
    assert count(connection, "_rlgym_meta") == 1


def test_the_authorizer_is_removed_afterwards(connection: sqlite3.Connection) -> None:
    run_script(connection, "INSERT INTO users VALUES ('u1', 'Ada');", restricted="data")
    connection.execute("CREATE TABLE later (id INTEGER)")  # would be denied if the authorizer were still set
    assert count(connection, "later") == 0


# --------------------------------------------------------------------------- run_script: diagnostics
def test_every_failing_statement_is_reported_with_line_and_table(connection: sqlite3.Connection) -> None:
    sql = "\n".join(
        [
            "INSERT INTO users (id, name) VALUES ('u1', 'Ada');",
            "INSERT INTO invoices (id) VALUES (1);",
            "INSERT INTO notes (id, title, owner_id, colour) VALUES ('n1', 't', 'u1', 'red');",
            "INSERT INTO notes (id, owner_id) VALUES ('n2', 'u1');",
            "INSERT INTO users (id, name) VALUES ('u1', 'Again');",
        ]
    )
    report = run_script(connection, sql, restricted="data")
    assert not report.ok and report.error_count == 4 and report.statements == 5
    assert report.errors[0].startswith("line 2, table 'invoices': no such table")
    assert report.errors[1].startswith("line 3, table 'notes':") and "colour" in report.errors[1]
    assert report.errors[2].startswith("line 4, table 'notes':") and "NOT NULL" in report.errors[2]
    assert report.errors[3].startswith("line 5, table 'users':") and "UNIQUE" in report.errors[3]


def test_the_list_of_reported_errors_is_capped_but_the_count_is_exact(connection: sqlite3.Connection) -> None:
    sql = "\n".join(f"INSERT INTO nowhere_{index} VALUES (1);" for index in range(35))
    report = run_script(connection, sql, restricted="data")
    assert report.error_count == 35 and len(report.errors) == 20


def test_without_diagnosis_only_the_first_error_is_reported(connection: sqlite3.Connection) -> None:
    report = run_script(connection, "INSERT INTO nowhere VALUES (1);\nINSERT INTO elsewhere VALUES (2);", restricted="data", diagnose=False)
    assert report.error_count == 1 and "nowhere" in report.errors[0]


def test_a_runaway_statement_is_stopped_by_the_time_limit(connection: sqlite3.Connection) -> None:
    sql = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) INSERT INTO users SELECT 'u' || i, 'x' FROM n;"
    report = run_script(connection, sql, restricted="data", timeout_seconds=0.2)
    assert not report.ok and report.errors == ["loading took longer than 0.2 seconds"]
    assert report.seconds < 30


def test_a_script_of_endless_short_statements_is_stopped_by_the_time_limit(connection: sqlite3.Connection) -> None:
    """No single statement is long: the clock has to be read between statements as well."""
    sql = "INSERT INTO users VALUES (hex(randomblob(12)), 'x');\n" * 400_000
    report = run_script(connection, sql, restricted="data", timeout_seconds=0.05)
    assert not report.ok and report.errors == ["loading took longer than 0.05 seconds"]
    assert report.seconds < 20


@pytest.mark.parametrize("where", ["file", "memory"])
def test_a_script_that_fills_the_disk_is_stopped_by_the_size_limit(tmp_path: Path, where: str) -> None:
    """Short statements that each add a lot of data: SQLite itself refuses to grow the database."""
    path = tmp_path / "grow.sqlite"
    conn = sqlite3.connect(path if where == "file" else ":memory:")
    try:
        conn.executescript(SCHEMA)
        conn.commit()
        row = "INSERT INTO users SELECT hex(randomblob(16)), hex(zeroblob(50000)) FROM (SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4);\n"
        report = run_script(conn, row * 400, restricted="data", max_bytes=2 * 1024 * 1024)
        pages = int(conn.execute("PRAGMA max_page_count").fetchone()[0])
    finally:
        conn.close()
    assert not report.ok and report.errors == ["the database grew beyond 2 MB"]
    assert pages > 1_000_000  # the cap was lifted again when the load ended
    if where == "file":
        assert path.stat().st_size <= 2 * 1024 * 1024 + 65536


def test_the_same_data_loads_when_the_limit_is_high_enough(connection: sqlite3.Connection) -> None:
    row = "INSERT INTO users SELECT hex(randomblob(16)), hex(zeroblob(50000)) FROM (SELECT 1 UNION ALL SELECT 2);\n"
    assert run_script(connection, row * 5, restricted="data", max_bytes=64 * 1024 * 1024).ok
    assert count(connection, "users") == 10


def test_one_oversized_value_is_refused_in_plain_words(connection: sqlite3.Connection) -> None:
    before = connection.getlimit(sqlite3.SQLITE_LIMIT_LENGTH)
    report = run_script(connection, "INSERT INTO users VALUES ('u1', hex(zeroblob(40000000)));", restricted="data")
    assert report.errors == ["line 1, table 'users': a single value is larger than 64 MB"]
    assert connection.getlimit(sqlite3.SQLITE_LIMIT_LENGTH) == before  # restored for whoever uses the connection next


def test_the_diagnosis_of_a_failed_script_runs_under_the_same_limits(connection: sqlite3.Connection) -> None:
    """Statements after the first failure are only ever executed by the diagnosis: it must not run away either."""
    sql = (
        "INSERT INTO nowhere VALUES (1);\n"
        "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n LIMIT 20000) INSERT INTO users SELECT 'u' || i, hex(zeroblob(100000)) FROM n;\n"
        "INSERT INTO elsewhere VALUES (2);\n"
    )
    report = run_script(connection, sql, restricted="data", max_bytes=4 * 1024 * 1024)
    assert not report.ok and report.errors == ["line 1, table 'nowhere': no such table: nowhere"]
    assert report.seconds < 20

    endless = "INSERT INTO nowhere VALUES (1);\nWITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT count(*) FROM n;\n"
    report = run_script(connection, endless, restricted="data", timeout_seconds=0.3)
    assert not report.ok and report.errors == ["line 1, table 'nowhere': no such table: nowhere"]
    assert report.seconds < 20


def test_seed_sql_error_keeps_its_problems() -> None:
    assert SeedSqlError("one thing").problems == ["one thing"]
    error = SeedSqlError(["first", "second"])
    assert error.problems == ["first", "second"] and str(error) == "first; second"
