"""``GymDatabase``: read/write helpers, read-only enforcement, transactions."""

from __future__ import annotations

import sqlite3

import pytest
from rlgym_sdk import (
    META_TABLE,
    SEQUENCE_TABLE,
    STEPS_TABLE,
    GymDatabase,
    ReadOnlyDatabaseError,
    ensure_internal_tables,
    placeholders,
    quote_ident,
)
from sqlalchemy.exc import IntegrityError, OperationalError


def ids_of(db, table="items") -> list:
    return [row["id"] for row in db.query(f"SELECT id FROM {table} ORDER BY id")]


def count_committed(path, table="log") -> int:
    """Row count as seen by an independent connection (i.e. committed data only)."""
    other = sqlite3.connect(path)
    try:
        return other.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]  # noqa: S608 - fixed table names
    finally:
        other.close()


# --------------------------------------------------------------------------- reads
def test_query_returns_plain_dicts_in_order(db):
    rows = db.query("SELECT id, name FROM users ORDER BY id")
    assert rows == [{"id": "u1", "name": "Ada"}, {"id": "u2", "name": "Bob"}]
    assert all(type(row) is dict for row in rows)


def test_query_binds_named_parameters_from_a_mapping_or_keywords(db):
    by_mapping = db.query("SELECT id FROM items WHERE owner_id = :owner ORDER BY id", {"owner": "u1"})
    by_keyword = db.query("SELECT id FROM items WHERE owner_id = :owner ORDER BY id", owner="u1")
    assert by_mapping == by_keyword == [{"id": "I-001"}, {"id": "I-002"}]


def test_keyword_parameters_override_the_mapping(db):
    assert db.scalar("SELECT :a", {"a": 1}, a=2) == 2
    assert db.one("SELECT :a AS a, :b AS b", {"a": 1, "b": 5}, a=9) == {"a": 9, "b": 5}


def test_parameters_are_bound_not_interpolated(db):
    hostile = "u1' OR '1'='1"
    assert db.query("SELECT id FROM users WHERE id = :id", id=hostile) == []
    assert db.scalar("SELECT :value", value=hostile) == hostile


def test_one_returns_the_first_row_or_none(db):
    assert db.one("SELECT id FROM users ORDER BY id DESC") == {"id": "u2"}
    assert db.one("SELECT id FROM users WHERE id = 'nobody'") is None


def test_scalar_returns_the_first_column_or_none(db):
    assert db.scalar("SELECT COUNT(*) FROM items") == 4
    assert db.scalar("SELECT name, id FROM users ORDER BY id") == "Ada"
    assert db.scalar("SELECT id FROM users WHERE id = 'nobody'") is None
    assert db.scalar("SELECT owner_id FROM items WHERE id = 'I-004'") is None


def test_exists(db):
    assert db.exists("SELECT 1 FROM users WHERE id = :id", id="u1") is True
    assert db.exists("SELECT 1 FROM users WHERE id = :id", {"id": "nobody"}) is False


def test_get_fetches_one_row_by_key(db):
    assert db.get("users", "u1") == {"id": "u1", "name": "Ada", "role": "editor"}
    assert db.get("users", "Bob", column="name") == {"id": "u2", "name": "Bob", "role": "viewer"}
    assert db.get("users", "nobody") is None
    assert db.get("counters", 7) == {"id": 7, "label": "seven"}


@pytest.mark.parametrize(("table", "column"), [("users; DROP TABLE users", "id"), ("users", "id = id OR 1"), ("", "id"), ("users", "")])
def test_get_rejects_invalid_identifiers(db, table, column):
    with pytest.raises(ValueError, match="invalid SQL identifier"):
        db.get(table, "u1", column=column)
    assert db.has_table("users")


def test_null_values_come_back_as_none(db):
    assert db.get("items", "I-004")["owner_id"] is None


# --------------------------------------------------------------------------- writes
def test_insert_adds_a_row_and_uses_column_defaults(db):
    db.insert("items", {"id": "I-100", "title": "new"})
    assert db.get("items", "I-100") == {"id": "I-100", "title": "new", "owner_id": None, "qty": 0, "tag": None, "tag_0": None}


def test_insert_needs_at_least_one_column(db):
    with pytest.raises(ValueError, match="at least one column"):
        db.insert("items", {})


def test_insert_rejects_invalid_identifiers(db):
    with pytest.raises(ValueError, match="invalid SQL identifier"):
        db.insert("items", {"id": "I-100", "title) VALUES ('x'); --": "boom"})
    with pytest.raises(ValueError, match="invalid SQL identifier"):
        db.insert("items (id) VALUES ('x'); --", {"id": "I-100"})
    assert ids_of(db) == ["I-001", "I-002", "I-003", "I-004"]


def test_insert_surfaces_constraint_violations(db):
    with pytest.raises(IntegrityError):
        db.insert("items", {"id": "I-001", "title": "duplicate primary key"})
    db.connection.rollback()
    with pytest.raises(IntegrityError):
        db.insert("items", {"id": "I-900", "title": "orphan", "owner_id": "nobody"})  # foreign keys are enforced
    db.connection.rollback()
    with pytest.raises(IntegrityError):
        db.insert("items", {"id": "I-901"})  # NOT NULL title


def test_insert_many_inserts_every_row(db):
    db.insert_many("log", [{"item_id": "I-001", "action": "a", "at": "t1"}, {"item_id": "I-002", "action": "b", "at": "t2"}])
    assert db.query("SELECT * FROM log ORDER BY item_id") == [
        {"item_id": "I-001", "action": "a", "at": "t1"},
        {"item_id": "I-002", "action": "b", "at": "t2"},
    ]


def test_insert_many_takes_its_columns_from_the_first_row(db):
    db.insert_many("log", [{"item_id": "r1", "action": "a"}, {"item_id": "r2", "at": "ignored: not a column of row one"}])
    assert db.query("SELECT * FROM log ORDER BY item_id") == [
        {"item_id": "r1", "action": "a", "at": None},
        {"item_id": "r2", "action": None, "at": None},
    ]


def test_insert_many_with_no_rows_is_a_no_op(db):
    assert db.insert_many("log", []) is None
    assert db.scalar("SELECT COUNT(*) FROM log") == 0


def test_update_changes_matching_rows_and_returns_the_count(db):
    assert db.update("items", {"qty": 10, "tag": "bulk"}, {"owner_id": "u1"}) == 2
    assert db.query("SELECT id, qty, tag FROM items ORDER BY id") == [
        {"id": "I-001", "qty": 10, "tag": "bulk"},
        {"id": "I-002", "qty": 10, "tag": "bulk"},
        {"id": "I-003", "qty": 3, "tag": "z"},
        {"id": "I-004", "qty": 4, "tag": "a"},
    ]


def test_update_returns_zero_when_nothing_matches(db):
    assert db.update("items", {"qty": 10}, {"id": "nope"}) == 0


def test_update_without_values_does_nothing(db):
    assert db.update("items", {}, {"id": "I-001"}) == 0
    assert db.get("items", "I-001")["qty"] == 1


def test_update_requires_a_where_clause(db):
    with pytest.raises(ValueError, match="where clause"):
        db.update("items", {"qty": 0}, {})
    assert db.scalar("SELECT SUM(qty) FROM items") == 10


def test_update_can_set_the_column_it_filters_on(db):
    assert db.update("items", {"tag": "renamed"}, {"tag": "a"}) == 2
    assert [row["id"] for row in db.query("SELECT id FROM items WHERE tag = 'renamed' ORDER BY id")] == ["I-001", "I-004"]


def test_update_can_set_null(db):
    assert db.update("items", {"tag": None}, {"id": "I-001"}) == 1
    assert db.get("items", "I-001")["tag"] is None


def test_delete_removes_matching_rows_and_returns_the_count(db):
    assert db.delete("items", {"owner_id": "u1"}) == 2
    assert ids_of(db) == ["I-003", "I-004"]
    assert db.delete("items", {"id": "nope"}) == 0


def test_delete_requires_a_where_clause(db):
    with pytest.raises(ValueError, match="where clause"):
        db.delete("items", {})
    assert len(ids_of(db)) == 4


def test_execute_runs_arbitrary_statements_and_returns_the_row_count(db):
    assert db.execute("UPDATE items SET qty = qty + 1 WHERE owner_id = :owner", owner="u1") == 2
    assert db.execute("DELETE FROM items WHERE qty > :q", {"q": 100}) == 0
    assert db.scalar("SELECT SUM(qty) FROM items") == 12


# --------------------------------------------------------------------------- where clauses
@pytest.mark.parametrize(
    ("where", "expected"),
    [
        ({"id": "I-001"}, ["I-001"]),
        ({"owner_id": "u1"}, ["I-001", "I-002"]),
        ({"owner_id": None}, ["I-004"]),
        ({"owner_id": "u1", "tag": "b"}, ["I-002"]),
        ({"id": ["I-001", "I-003"]}, ["I-001", "I-003"]),
        ({"id": ("I-002",)}, ["I-002"]),
        ({"tag": {"a"}}, ["I-001", "I-004"]),
        ({"tag": frozenset({"z", "b"})}, ["I-002", "I-003"]),
        ({"id": []}, []),
        ({"id": [], "owner_id": "u1"}, []),
        ({"id": ["I-001", "I-002", "I-003"], "owner_id": "u1"}, ["I-001", "I-002"]),
        ({"tag": ["a", "b"], "tag_0": ["z"]}, ["I-001", "I-002"]),
        ({"qty": 3}, ["I-003"]),
        ({"id": ["nope"]}, []),
    ],
    ids=lambda value: None,
)
def test_where_semantics_equal_null_and_membership(db, where, expected):
    """``None`` → IS NULL, a list/tuple/set → IN (...), an empty list matches nothing, clauses are ANDed."""
    assert db.update("items", {"title": "hit"}, where) == len(expected)
    assert [row["id"] for row in db.query("SELECT id FROM items WHERE title = 'hit' ORDER BY id")] == expected
    assert db.delete("items", where) == len(expected)
    assert set(ids_of(db)) == {"I-001", "I-002", "I-003", "I-004"} - set(expected)


def test_where_rejects_invalid_column_names(db):
    with pytest.raises(ValueError, match="invalid SQL identifier"):
        db.delete("items", {"1 = 1 OR id": "x"})
    assert len(ids_of(db)) == 4


def test_list_filter_and_scalar_filter_on_similarly_named_columns_do_not_mix(db):
    """Regression: the parameters of ``tag IN (...)`` and of ``tag_0 = ...`` used to share a name, so the
    scalar value silently replaced the first list item and the wrong rows were changed."""
    where = {"tag": ["a", "b"], "tag_0": "z"}
    # rows: I-001 (a, z)  I-002 (b, z)  I-003 (z, z)  I-004 (a, q)   → matches I-001 and I-002 only
    assert db.update("items", {"title": "hit"}, where) == 2
    assert [row["id"] for row in db.query("SELECT id FROM items WHERE title = 'hit' ORDER BY id")] == ["I-001", "I-002"]
    assert db.delete("items", where) == 2
    assert ids_of(db) == ["I-003", "I-004"]


def test_scalar_filter_before_list_filter_on_similarly_named_columns(db):
    assert db.delete("items", {"tag_0": "z", "tag": ["a", "b"]}) == 2
    assert ids_of(db) == ["I-003", "I-004"]


def test_update_values_and_filters_on_the_same_columns_stay_separate(db):
    assert db.update("items", {"tag": "new", "tag_0": "new0"}, {"tag": ["a", "b"], "tag_0": "z"}) == 2
    assert db.query("SELECT id, tag, tag_0 FROM items ORDER BY id") == [
        {"id": "I-001", "tag": "new", "tag_0": "new0"},
        {"id": "I-002", "tag": "new", "tag_0": "new0"},
        {"id": "I-003", "tag": "z", "tag_0": "z"},
        {"id": "I-004", "tag": "a", "tag_0": "q"},
    ]


# --------------------------------------------------------------------------- identifiers
@pytest.mark.parametrize("name", ["users", "_x", "a1", "A_b", "_rlgym_meta", "x" * 200])
def test_quote_ident_accepts_plain_identifiers(name):
    assert quote_ident(name) == f'"{name}"'


@pytest.mark.parametrize(
    "name",
    ["", "1a", "a b", "a-b", "a.b", 'a"b', "a'b", "a;b", "a\tb", " a", "a ", "é", "a`b", "a)", "users--", "users\n", "\nusers", "a\x00"],
)
def test_quote_ident_rejects_everything_else(name):
    with pytest.raises(ValueError, match="invalid SQL identifier"):
        quote_ident(name)


def test_placeholders_builds_an_in_list(db):
    sql, params = placeholders("p", ["I-001", "I-003"])
    assert (sql, params) == (":p0, :p1", {"p0": "I-001", "p1": "I-003"})
    rows = db.query(f"SELECT id FROM items WHERE id IN ({sql}) ORDER BY id", params)
    assert [row["id"] for row in rows] == ["I-001", "I-003"]


def test_placeholders_for_no_values_matches_nothing(db):
    sql, params = placeholders("p", [])
    assert (sql, params) == ("NULL", {})
    assert db.query(f"SELECT id FROM items WHERE id IN ({sql})", params) == []


# --------------------------------------------------------------------------- read-only handles
def test_flagged_read_only_handle_refuses_every_write_helper(handle):
    read_only = GymDatabase(handle.connection, read_only=True)
    assert read_only.read_only is True
    attempts = [
        lambda: read_only.execute("DELETE FROM items"),
        lambda: read_only.insert("log", {"item_id": "x"}),
        lambda: read_only.insert_many("log", [{"item_id": "x"}]),
        lambda: read_only.update("items", {"qty": 0}, {"id": "I-001"}),
        lambda: read_only.delete("items", {"id": "I-001"}),
    ]
    for attempt in attempts:
        with pytest.raises(ReadOnlyDatabaseError, match="read-only"):
            attempt()
    assert read_only.scalar("SELECT COUNT(*) FROM items") == 4
    assert read_only.scalar("SELECT SUM(qty) FROM items") == 10
    assert read_only.scalar("SELECT COUNT(*) FROM log") == 0


def test_read_only_helpers_refuse_before_validating_arguments(handle):
    read_only = GymDatabase(handle.connection, read_only=True)
    with pytest.raises(ReadOnlyDatabaseError):
        read_only.insert_many("log", [])
    with pytest.raises(ReadOnlyDatabaseError):
        read_only.update("items", {}, {})


def test_read_only_file_handle_blocks_raw_sql_too(db_path, open_db):
    handle = open_db(db_path, read_only=True)
    assert handle.db.read_only is True
    with pytest.raises(ReadOnlyDatabaseError):
        handle.db.insert("log", {"item_id": "x"})
    for statement in (
        "INSERT INTO log VALUES ('x', 'x', 'x')",
        "UPDATE items SET qty = 0",
        "DELETE FROM items",
        "DROP TABLE items",
        "CREATE TABLE sneaky (id TEXT)",
    ):
        with pytest.raises(OperationalError, match="readonly"):
            handle.connection.exec_driver_sql(statement)
    assert handle.db.scalar("SELECT COUNT(*) FROM items") == 4
    assert count_committed(db_path, "items") == 4


def test_writable_handle_is_not_read_only(db):
    assert db.read_only is False
    assert db.dialect == "sqlite"


# --------------------------------------------------------------------------- query_only
def test_query_only_blocks_sdk_and_raw_writes_then_restores(db):
    with db.query_only() as inside:
        assert inside is db and db.read_only is True
        with pytest.raises(ReadOnlyDatabaseError):
            db.insert("log", {"item_id": "x"})
        with pytest.raises(OperationalError, match="readonly"):
            db.connection.exec_driver_sql("INSERT INTO log VALUES ('x', 'x', 'x')")
        with pytest.raises(OperationalError, match="readonly"):
            db.connection.exec_driver_sql("DROP TABLE items")
        assert db.scalar("SELECT COUNT(*) FROM users") == 2
    assert db.read_only is False
    db.insert("log", {"item_id": "after", "action": "ok", "at": "t"})
    db.connection.exec_driver_sql("INSERT INTO log VALUES ('raw', 'ok', 't')")
    assert db.scalar("SELECT COUNT(*) FROM log") == 2


def test_query_only_is_lifted_even_when_the_block_raises(db):
    with pytest.raises(RuntimeError), db.query_only():
        raise RuntimeError("tool crashed")
    assert db.read_only is False
    db.connection.exec_driver_sql("INSERT INTO log VALUES ('raw', 'ok', 't')")
    assert db.scalar("SELECT COUNT(*) FROM log") == 1


def test_query_only_keeps_a_read_only_handle_read_only(handle):
    read_only = GymDatabase(handle.connection, read_only=True)
    with read_only.query_only():
        assert read_only.read_only is True
    assert read_only.read_only is True


def test_nested_query_only_current_behaviour(db):
    """Design note: leaving the inner block switches the engine-level guard off for the rest of the outer
    block (SDK writes stay blocked by the flag; raw SQL does not)."""
    with db.query_only():
        with db.query_only():
            pass
        assert db.read_only is True
        with pytest.raises(ReadOnlyDatabaseError):
            db.insert("log", {"item_id": "sdk"})
        db.connection.exec_driver_sql("INSERT INTO log VALUES ('raw', 'x', 'x')")
    assert db.scalar("SELECT COUNT(*) FROM log") == 1


def test_query_only_on_other_dialects_falls_back_to_the_flag(handle):
    class Portable(GymDatabase):
        @property
        def dialect(self) -> str:
            return "postgresql"

    db = Portable(handle.connection)
    with db.query_only():
        assert db.read_only is True
        with pytest.raises(ReadOnlyDatabaseError):
            db.insert("log", {"item_id": "x"})
    assert db.read_only is False
    db.insert("log", {"item_id": "after"})
    with pytest.raises(RuntimeError), db.query_only():
        raise RuntimeError("boom")
    assert db.read_only is False


# --------------------------------------------------------------------------- transactions
def test_transaction_commits_on_success(db, db_path):
    with db.transaction() as inside:
        assert inside is db
        db.insert("log", {"item_id": "I-001", "action": "kept", "at": "t"})
        assert count_committed(db_path) == 0  # not visible to others until the block ends
    assert count_committed(db_path) == 1


def test_transaction_rolls_back_every_change_on_error(db, db_path):
    with pytest.raises(RuntimeError, match="boom"), db.transaction():
        db.insert("log", {"item_id": "I-001", "action": "lost", "at": "t"})
        db.update("items", {"qty": 99}, {"id": "I-001"})
        db.delete("items", {"id": "I-002"})
        db.execute("UPDATE users SET name = 'changed'")
        raise RuntimeError("boom")
    assert db.scalar("SELECT COUNT(*) FROM log") == 0
    assert db.get("items", "I-001")["qty"] == 1
    assert db.get("items", "I-002") is not None
    assert db.get("users", "u1")["name"] == "Ada"
    assert count_committed(db_path) == 0


def test_transaction_rolls_back_on_base_exceptions_too(db):
    with pytest.raises(KeyboardInterrupt), db.transaction():
        db.insert("log", {"item_id": "I-001", "action": "lost", "at": "t"})
        raise KeyboardInterrupt
    assert db.scalar("SELECT COUNT(*) FROM log") == 0


def test_transaction_rolls_back_when_a_statement_fails(db):
    with pytest.raises(IntegrityError), db.transaction():
        db.insert("log", {"item_id": "I-001", "action": "lost", "at": "t"})
        db.insert("items", {"id": "I-001", "title": "duplicate"})
    assert db.scalar("SELECT COUNT(*) FROM log") == 0


def test_consecutive_transactions_are_independent(db, db_path):
    with db.transaction():
        db.insert("log", {"item_id": "first", "action": "kept", "at": "t"})
    with pytest.raises(RuntimeError), db.transaction():
        db.insert("log", {"item_id": "second", "action": "lost", "at": "t"})
        raise RuntimeError("boom")
    with db.transaction():
        db.insert("log", {"item_id": "third", "action": "kept", "at": "t"})
    assert [row["item_id"] for row in db.query("SELECT item_id FROM log ORDER BY rowid")] == ["first", "third"]
    assert count_committed(db_path) == 2


def test_work_pending_before_a_transaction_is_committed_at_its_start(db, db_path):
    """``transaction()`` makes a clean boundary: earlier autobegun work is committed, not rolled back with the block."""
    db.insert("log", {"item_id": "pending", "action": "before", "at": "t"})
    assert count_committed(db_path) == 0
    with pytest.raises(RuntimeError), db.transaction():
        assert count_committed(db_path) == 1
        db.insert("log", {"item_id": "inner", "action": "lost", "at": "t"})
        raise RuntimeError("boom")
    assert [row["item_id"] for row in db.query("SELECT item_id FROM log")] == ["pending"]


def test_nested_transactions_current_behaviour(db):
    """Design note: transactions do not nest — entering an inner block commits the outer block's work so far."""
    with pytest.raises(RuntimeError), db.transaction():
        db.insert("log", {"item_id": "outer-before", "action": "x", "at": "t"})
        with db.transaction():
            db.insert("log", {"item_id": "inner", "action": "x", "at": "t"})
        db.insert("log", {"item_id": "outer-after", "action": "x", "at": "t"})
        raise RuntimeError("boom")
    assert [row["item_id"] for row in db.query("SELECT item_id FROM log ORDER BY rowid")] == ["outer-before", "inner"]


def test_reads_inside_a_transaction_see_its_own_writes(db):
    with db.transaction():
        db.insert("items", {"id": "I-100", "title": "new"})
        assert db.get("items", "I-100")["title"] == "new"
        assert db.scalar("SELECT COUNT(*) FROM items") == 5


# --------------------------------------------------------------------------- tables
def test_table_names_are_sorted_and_hide_internal_tables_by_default(db):
    assert db.table_names() == ["counters", "items", "log", "things", "users"]
    assert db.table_names(include_internal=True) == [META_TABLE, SEQUENCE_TABLE, STEPS_TABLE, "counters", "items", "log", "things", "users"]


def test_table_names_ignore_views_indexes_and_sqlite_internals(db):
    db.connection.exec_driver_sql("CREATE VIEW item_titles AS SELECT title FROM items")
    db.connection.exec_driver_sql("CREATE INDEX idx_items_owner ON items(owner_id)")
    db.connection.exec_driver_sql("CREATE TABLE auto (id INTEGER PRIMARY KEY AUTOINCREMENT)")  # creates sqlite_sequence
    assert db.table_names() == ["auto", "counters", "items", "log", "things", "users"]


def test_has_table(db):
    assert db.has_table("users") is True
    assert db.has_table(META_TABLE) is True
    assert db.has_table("nope") is False
    assert db.has_table("") is False


def test_internal_table_names_share_the_reserved_prefix():
    assert (META_TABLE, SEQUENCE_TABLE, STEPS_TABLE) == ("_rlgym_meta", "_rlgym_sequences", "_rlgym_steps")


def test_ensure_internal_tables_is_idempotent_and_keeps_data(db):
    db.insert(META_TABLE, {"key": "k", "value": "v"})
    db.insert(SEQUENCE_TABLE, {"name": "s", "value": 3})
    ensure_internal_tables(db)
    ensure_internal_tables(db)
    assert db.get(META_TABLE, "k", column="key") == {"key": "k", "value": "v"}
    assert db.get(SEQUENCE_TABLE, "s", column="name") == {"name": "s", "value": 3}
    assert db.scalar(f"SELECT COUNT(*) FROM {STEPS_TABLE}") == 0


def test_ensure_internal_tables_creates_them_on_a_bare_database(tmp_path):
    from rlgym_envruntime.sqlite_backend import open_sqlite

    handle = open_sqlite(tmp_path / "bare.sqlite", create=True)
    try:
        assert handle.db.table_names(include_internal=True) == []
        ensure_internal_tables(handle.db)
        assert handle.db.table_names(include_internal=True) == [META_TABLE, SEQUENCE_TABLE, STEPS_TABLE]
        assert handle.db.table_names() == []
        columns = [row[1] for row in handle.connection.exec_driver_sql(f"PRAGMA table_info({STEPS_TABLE})").fetchall()]
        assert columns == [
            "step_index",
            "tool_name",
            "call_id",
            "arguments",
            "result",
            "status",
            "error_code",
            "env_time",
            "duration_ms",
            "shaping_delta",
            "events",
        ]
    finally:
        handle.close()


def test_connection_property_exposes_the_sqlalchemy_connection(db, handle):
    assert db.connection is handle.connection
