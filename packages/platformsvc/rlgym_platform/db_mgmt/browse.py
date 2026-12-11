"""Read-only inspection of any gym database: schema, table rows, gym views, SQL console, change markers.

Everything here works on a :class:`DbHandle` opened read-only (SQLite ``mode=ro`` + ``query_only``;
PostgreSQL ``default_transaction_read_only`` + ``statement_timeout``). Statement validation is defence in
depth on top of the read-only connection.
"""

from __future__ import annotations

import json
import time
from typing import Any

from rlgym_core import GymView, StateDiff
from rlgym_envruntime import (
    DbHandle,
    SqlGuardError,
    assert_read_only_sql,
    compute_diff,
    describe_schema,
    is_internal,
)
from rlgym_sdk import GymDatabase, quote_ident
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

from ..errors import Invalid, NotFound, Unavailable

MAX_CELL_CHARS = 4000


def open_postgres_readonly(dsn: str, *, timeout_seconds: float = 5.0) -> DbHandle:
    """Read-only handle on an external PostgreSQL database (``dsn`` is a ``postgresql://`` URL)."""
    url = normalize_postgres_dsn(dsn)
    options = f"-c default_transaction_read_only=on -c statement_timeout={int(timeout_seconds * 1000)} -c idle_in_transaction_session_timeout=30000"
    engine = create_engine(url, poolclass=NullPool, connect_args={"options": options, "connect_timeout": 5})
    try:
        connection = engine.connect()
    except SQLAlchemyError as exc:
        engine.dispose()
        raise Unavailable(f"Could not connect to PostgreSQL: {_first_line(exc)}") from exc
    return DbHandle(engine=engine, connection=connection, db=GymDatabase(connection, read_only=True), path=None)


def normalize_postgres_dsn(dsn: str) -> str:
    dsn = dsn.strip()
    for prefix in ("postgresql+psycopg://", "postgresql+asyncpg://", "postgresql://", "postgres://"):
        if dsn.startswith(prefix):
            return "postgresql+psycopg://" + dsn[len(prefix) :]
    raise Invalid("The connection string must start with postgresql://", details={"field": "dsn"})


def _first_line(exc: BaseException) -> str:
    text = str(getattr(exc, "orig", None) or exc).strip()
    return text.splitlines()[0] if text else type(exc).__name__


def _cell(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, (bytes, bytearray, memoryview)):
        return f"<{len(bytes(value))} bytes>"
    text = value if isinstance(value, str) else str(value)
    return text if len(text) <= MAX_CELL_CHARS else text[:MAX_CELL_CHARS] + f"… (+{len(text) - MAX_CELL_CHARS} chars)"


def pk_key(pk: Any) -> str:
    """Stable string key for a primary-key value (scalar or list), matching ``RowChange.pk``."""
    return json.dumps(pk, sort_keys=True, default=str)


# --------------------------------------------------------------------------- schema
def schema(db: GymDatabase, *, with_counts: bool = True) -> dict[str, Any]:
    return describe_schema(db, with_counts=with_counts).model_dump()


def _table_names(db: GymDatabase) -> list[str]:
    return [name for name in inspect(db.connection).get_table_names() if not is_internal(name)]


def _require_table(db: GymDatabase, table: str) -> None:
    if table not in _table_names(db):
        raise NotFound(f"Table {table!r} does not exist.")


# --------------------------------------------------------------------------- change markers
def change_index(initial: GymDatabase, current: GymDatabase) -> tuple[StateDiff, dict[str, dict[str, dict[str, Any]]]]:
    """Diff ``current`` against ``initial`` and index the changes by table and primary key."""
    diff = compute_diff(initial, current)
    index: dict[str, dict[str, dict[str, Any]]] = {}
    for change in diff.changes:
        index.setdefault(change.table, {})[pk_key(change.pk)] = {
            "op": change.op,
            "changed_columns": change.changed_columns,
            "before": {key: _cell(value) for key, value in (change.before or {}).items()} if change.op != "insert" else None,
        }
    return diff, index


# --------------------------------------------------------------------------- rows
def table_page(
    db: GymDatabase,
    table: str,
    *,
    page: int = 1,
    page_size: int = 50,
    changes: dict[str, dict[str, Any]] | None = None,
    only_changed: bool = False,
) -> dict[str, Any]:
    """One page of a table, ordered by primary key, with optional per-row change markers."""
    _require_table(db, table)
    page, page_size = max(1, page), max(1, min(page_size, 500))
    inspector = inspect(db.connection)
    columns = [column["name"] for column in inspector.get_columns(table)]
    pk = list(inspector.get_pk_constraint(table).get("constrained_columns") or [])
    order = ", ".join(quote_ident(column) for column in pk) if pk else ("rowid" if db.dialect == "sqlite" else quote_ident(columns[0]))
    quoted = quote_ident(table)
    total = int(db.scalar(f"SELECT COUNT(*) FROM {quoted}") or 0)

    def key_of(row: dict[str, Any]) -> str | None:
        if not pk:
            return None
        return pk_key(row[pk[0]] if len(pk) == 1 else [row[column] for column in pk])

    if only_changed and changes is not None:
        # Changed rows are few: fetch all keys in order and keep the changed ones.
        wanted = {key for key, change in changes.items() if change["op"] != "delete"}
        rows = [row for row in db.query(f"SELECT * FROM {quoted} ORDER BY {order}") if key_of(row) in wanted]
        total = len(rows)
        rows = rows[(page - 1) * page_size : page * page_size]
    else:
        rows = db.query(f"SELECT * FROM {quoted} ORDER BY {order} LIMIT :limit OFFSET :offset", limit=page_size, offset=(page - 1) * page_size)

    markers: list[dict[str, Any] | None] = []
    for row in rows:
        marker = changes.get(key_of(row) or "") if changes else None
        markers.append({"op": marker["op"], "changed_columns": marker["changed_columns"], "before": marker["before"]} if marker else None)
    deleted = []
    if changes and page == 1:
        deleted = [change["before"] for change in changes.values() if change["op"] == "delete" and change.get("before")]
    return {
        "table": table,
        "columns": columns,
        "primary_key": pk,
        "rows": [[_cell(row.get(column)) for column in columns] for row in rows],
        "markers": markers,
        "deleted_rows": deleted,
        "total": total,
        "page": page,
        "page_size": page_size,
        "has_more": page * page_size < total,
    }


def view_page(
    db: GymDatabase, view: GymView, *, page: int = 1, page_size: int = 50, changes: dict[str, dict[str, Any]] | None = None
) -> dict[str, Any]:
    """One page of a gym-defined view. The first column is the base table's primary key (change markers)."""
    try:
        assert_read_only_sql(view.sql, db.dialect)
    except SqlGuardError as exc:
        raise Invalid(f"View {view.id!r} is not a read-only query: {exc}") from exc
    page, page_size = max(1, page), max(1, min(page_size, 500))
    sql = view.sql.strip().rstrip(";")
    try:
        total = int(db.scalar(f"SELECT COUNT(*) FROM ({sql}) AS _v") or 0)
        result = db.connection.exec_driver_sql(f"SELECT * FROM ({sql}) AS _v LIMIT {int(page_size)} OFFSET {int((page - 1) * page_size)}")
        columns = list(result.keys())
        rows = [list(row) for row in result.fetchall()]
    except SQLAlchemyError as exc:
        raise Invalid(f"View {view.id!r} failed: {_first_line(exc)}") from exc
    markers: list[dict[str, Any] | None] = []
    for row in rows:
        marker = changes.get(pk_key(row[0])) if changes and row else None
        markers.append({"op": marker["op"], "changed_columns": marker["changed_columns"]} if marker else None)
    return {
        "view": view.id,
        "label": view.label,
        "base_table": view.base_table,
        "columns": columns,
        "rows": [[_cell(value) for value in row] for row in rows],
        "markers": markers,
        "total": total,
        "page": page,
        "page_size": page_size,
        "has_more": page * page_size < total,
    }


# --------------------------------------------------------------------------- SQL console
def run_query(handle: DbHandle, sql: str, *, row_limit: int, timeout_seconds: float) -> dict[str, Any]:
    """Execute one read-only statement with a row limit and a timeout (spec §19)."""
    dialect = handle.db.dialect
    try:
        assert_read_only_sql(sql, dialect)
    except SqlGuardError as exc:
        raise Invalid(f"Query rejected: {exc}", details={"reason": "not_read_only"}) from exc
    started = time.perf_counter()
    if dialect == "sqlite":
        handle.set_timeout(timeout_seconds)
    try:
        result = handle.connection.exec_driver_sql(sql.strip().rstrip(";"))
        columns = list(result.keys())
        fetched = result.fetchmany(row_limit + 1)
        result.close()
    except SQLAlchemyError as exc:
        message = _first_line(exc)
        if "interrupted" in message.lower() or "statement timeout" in message.lower():
            raise Invalid(f"The query exceeded the time limit of {timeout_seconds:g} s.", details={"reason": "timeout"}) from exc
        raise Invalid(f"Query failed: {message}", details={"reason": "sql_error"}) from exc
    finally:
        if dialect == "sqlite":
            handle.set_timeout(None)
        if handle.connection.in_transaction():
            handle.connection.rollback()
    truncated = len(fetched) > row_limit
    return {
        "columns": columns,
        "rows": [[_cell(value) for value in row] for row in fetched[:row_limit]],
        "row_count": min(len(fetched), row_limit),
        "truncated": truncated,
        "row_limit": row_limit,
        "duration_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def sample_rows(db: GymDatabase, table: str, limit: int = 5) -> dict[str, Any]:
    page = table_page(db, table, page=1, page_size=limit)
    return {"columns": page["columns"], "rows": page["rows"], "total": page["total"]}
