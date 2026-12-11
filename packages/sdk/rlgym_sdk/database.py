"""Dialect-neutral database handle given to tools and verifiers (``ctx.db``).

Wraps one SQLAlchemy connection that is scoped to a single environment instance. SQL uses named
parameters (``:name``) and must stay portable between SQLite and PostgreSQL.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import Any

from rlgym_core import INTERNAL_TABLE_PREFIX
from sqlalchemy import text
from sqlalchemy.engine import Connection

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

META_TABLE = f"{INTERNAL_TABLE_PREFIX}meta"
SEQUENCE_TABLE = f"{INTERNAL_TABLE_PREFIX}sequences"
STEPS_TABLE = f"{INTERNAL_TABLE_PREFIX}steps"


class ReadOnlyDatabaseError(RuntimeError):
    """A write was attempted through a read-only handle."""


def quote_ident(name: str) -> str:
    if not _IDENT.fullmatch(name):
        raise ValueError(f"invalid SQL identifier: {name!r}")
    return f'"{name}"'


class GymDatabase:
    def __init__(self, connection: Connection, *, read_only: bool = False) -> None:
        self._conn = connection
        self._read_only = read_only

    # ------------------------------------------------------------------ properties
    @property
    def dialect(self) -> str:
        return self._conn.dialect.name

    @property
    def read_only(self) -> bool:
        return self._read_only

    @property
    def connection(self) -> Connection:
        """Underlying SQLAlchemy connection (platform use; gym code should not need it)."""
        return self._conn

    # ------------------------------------------------------------------ reads
    def query(self, sql: str, params: Mapping[str, Any] | None = None, **kwargs: Any) -> list[dict[str, Any]]:
        result = self._conn.execute(text(sql), {**(params or {}), **kwargs})
        return [dict(row) for row in result.mappings().all()]

    def one(self, sql: str, params: Mapping[str, Any] | None = None, **kwargs: Any) -> dict[str, Any] | None:
        result = self._conn.execute(text(sql), {**(params or {}), **kwargs})
        row = result.mappings().first()
        return dict(row) if row is not None else None

    def scalar(self, sql: str, params: Mapping[str, Any] | None = None, **kwargs: Any) -> Any:
        result = self._conn.execute(text(sql), {**(params or {}), **kwargs})
        row = result.first()
        return row[0] if row is not None else None

    def exists(self, sql: str, params: Mapping[str, Any] | None = None, **kwargs: Any) -> bool:
        return self.one(sql, params, **kwargs) is not None

    def get(self, table: str, key: Any, *, column: str = "id") -> dict[str, Any] | None:
        """Fetch one row by a single-column key."""
        return self.one(f"SELECT * FROM {quote_ident(table)} WHERE {quote_ident(column)} = :key", {"key": key})

    # ------------------------------------------------------------------ writes
    def _check_writable(self) -> None:
        if self._read_only:
            raise ReadOnlyDatabaseError("this database handle is read-only")

    def execute(self, sql: str, params: Mapping[str, Any] | None = None, **kwargs: Any) -> int:
        self._check_writable()
        result = self._conn.execute(text(sql), {**(params or {}), **kwargs})
        return result.rowcount if result.rowcount is not None else 0

    def insert(self, table: str, row: Mapping[str, Any]) -> None:
        self._check_writable()
        columns = list(row.keys())
        if not columns:
            raise ValueError("insert needs at least one column")
        cols_sql = ", ".join(quote_ident(c) for c in columns)
        vals_sql = ", ".join(f":{c}" for c in columns)
        self._conn.execute(text(f"INSERT INTO {quote_ident(table)} ({cols_sql}) VALUES ({vals_sql})"), dict(row))

    def insert_many(self, table: str, rows: Sequence[Mapping[str, Any]]) -> None:
        self._check_writable()
        if not rows:
            return
        columns = list(rows[0].keys())
        cols_sql = ", ".join(quote_ident(c) for c in columns)
        vals_sql = ", ".join(f":{c}" for c in columns)
        self._conn.execute(
            text(f"INSERT INTO {quote_ident(table)} ({cols_sql}) VALUES ({vals_sql})"),
            [{c: row.get(c) for c in columns} for row in rows],
        )

    def update(self, table: str, values: Mapping[str, Any], where: Mapping[str, Any]) -> int:
        self._check_writable()
        if not values:
            return 0
        if not where:
            raise ValueError("update requires a where clause")
        set_sql = ", ".join(f"{quote_ident(c)} = :v_{c}" for c in values)
        where_sql, where_params = _where(where)
        params = {f"v_{c}": v for c, v in values.items()} | where_params
        result = self._conn.execute(text(f"UPDATE {quote_ident(table)} SET {set_sql} WHERE {where_sql}"), params)
        return result.rowcount or 0

    def delete(self, table: str, where: Mapping[str, Any]) -> int:
        self._check_writable()
        if not where:
            raise ValueError("delete requires a where clause")
        where_sql, where_params = _where(where)
        result = self._conn.execute(text(f"DELETE FROM {quote_ident(table)} WHERE {where_sql}"), where_params)
        return result.rowcount or 0

    # ------------------------------------------------------------------ transactions
    @contextmanager
    def transaction(self) -> Iterator[GymDatabase]:
        """Run a block atomically: commit on success, roll back on any exception."""
        if self._conn.in_transaction():
            # Autobegun by an earlier statement; make it a clean boundary.
            self._conn.commit()
        self._conn.begin()
        try:
            yield self
        except BaseException:
            self._conn.rollback()
            raise
        else:
            self._conn.commit()

    @contextmanager
    def query_only(self) -> Iterator[GymDatabase]:
        """Temporarily forbid writes at the engine level (used while a ``read_only`` tool runs)."""
        if self.dialect != "sqlite":
            previous = self._read_only
            self._read_only = True
            try:
                yield self
            finally:
                self._read_only = previous
            return
        self._conn.exec_driver_sql("PRAGMA query_only = ON")
        previous = self._read_only
        self._read_only = True
        try:
            yield self
        finally:
            self._read_only = previous
            self._conn.exec_driver_sql("PRAGMA query_only = OFF")

    # ------------------------------------------------------------------ misc
    def table_names(self, *, include_internal: bool = False) -> list[str]:
        if self.dialect == "sqlite":
            rows = self.query("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
        else:
            rows = self.query(
                "SELECT table_name AS name FROM information_schema.tables "
                "WHERE table_schema = current_schema() AND table_type = 'BASE TABLE' ORDER BY table_name"
            )
        names = [row["name"] for row in rows]
        if not include_internal:
            names = [n for n in names if not n.startswith(INTERNAL_TABLE_PREFIX)]
        return names

    def has_table(self, name: str) -> bool:
        return name in self.table_names(include_internal=True)


def _where(where: Mapping[str, Any]) -> tuple[str, dict[str, Any]]:
    clauses: list[str] = []
    params: dict[str, Any] = {}
    # Parameter names are positional: names derived from the column would collide for columns such
    # as ``tag`` (list item 0 → ``w_tag_0``) and ``tag_0`` (scalar → ``w_tag_0``).
    for position, (column, value) in enumerate(where.items()):
        ident = quote_ident(column)
        if value is None:
            clauses.append(f"{ident} IS NULL")
        elif isinstance(value, (list, tuple, set, frozenset)):
            values = list(value)
            if not values:
                clauses.append("1 = 0")
                continue
            names = []
            for index, item in enumerate(values):
                key = f"w{position}_{index}"
                params[key] = item
                names.append(f":{key}")
            clauses.append(f"{ident} IN ({', '.join(names)})")
        else:
            params[f"w{position}"] = value
            clauses.append(f"{ident} = :w{position}")
    return " AND ".join(clauses), params


def ensure_internal_tables(db: GymDatabase) -> None:
    """Create the runtime bookkeeping tables (D-06) if they are missing."""
    big = "BIGINT" if db.dialect != "sqlite" else "INTEGER"
    db.connection.execute(text(f"CREATE TABLE IF NOT EXISTS {META_TABLE} (key TEXT PRIMARY KEY, value TEXT NOT NULL)"))
    db.connection.execute(
        text(f"CREATE TABLE IF NOT EXISTS {SEQUENCE_TABLE} (name TEXT PRIMARY KEY, value {big} NOT NULL)")
    )
    db.connection.execute(
        text(
            f"CREATE TABLE IF NOT EXISTS {STEPS_TABLE} ("
            "step_index INTEGER PRIMARY KEY, tool_name TEXT NOT NULL, call_id TEXT, arguments TEXT NOT NULL, "
            "result TEXT NOT NULL, status TEXT NOT NULL, error_code TEXT, env_time TEXT NOT NULL, "
            "duration_ms REAL, shaping_delta REAL, events TEXT)"
        )
    )


def placeholders(prefix: str, values: Iterable[Any]) -> tuple[str, dict[str, Any]]:
    """Build ``:p0, :p1, …`` plus the parameter dict for an ``IN (...)`` clause."""
    params = {f"{prefix}{index}": value for index, value in enumerate(values)}
    return ", ".join(f":{name}" for name in params) or "NULL", params
