"""Schema introspection, canonical dumps, logical state hash and row-level diffs (spec §5)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from rlgym_core import (
    INTERNAL_TABLE_PREFIX,
    ColumnInfo,
    ForeignKeyInfo,
    RowChange,
    SchemaInfo,
    StateDiff,
    TableInfo,
    canonical_json,
)
from rlgym_sdk import SEQUENCE_TABLE, GymDatabase, quote_ident
from sqlalchemy import inspect

#: Internal tables that are part of the *behavioural* state and therefore of the hash (D-07).
HASHED_INTERNAL_TABLES = frozenset({SEQUENCE_TABLE})


def is_internal(table: str) -> bool:
    return table.startswith(INTERNAL_TABLE_PREFIX)


def describe_schema(db: GymDatabase, *, include_internal: bool = False, with_counts: bool = False) -> SchemaInfo:
    inspector = inspect(db.connection)
    tables: list[TableInfo] = []
    for name in sorted(inspector.get_table_names()):
        if is_internal(name) and not include_internal:
            continue
        pk = list(inspector.get_pk_constraint(name).get("constrained_columns") or [])
        columns = [
            ColumnInfo(
                name=col["name"],
                type=str(col.get("type", "")),
                nullable=bool(col.get("nullable", True)),
                primary_key=col["name"] in pk,
                default=None if col.get("default") is None else str(col.get("default")),
            )
            for col in inspector.get_columns(name)
        ]
        fks = [
            ForeignKeyInfo(
                columns=list(fk.get("constrained_columns") or []),
                referred_table=fk.get("referred_table") or "",
                referred_columns=list(fk.get("referred_columns") or []),
            )
            for fk in inspector.get_foreign_keys(name)
        ]
        count = int(db.scalar(f"SELECT COUNT(*) FROM {quote_ident(name)}") or 0) if with_counts else None
        tables.append(TableInfo(name=name, columns=columns, primary_key=pk, foreign_keys=fks, row_count=count))
    return SchemaInfo(engine=db.dialect, tables=tables)


def _plain(value: Any) -> Any:
    if isinstance(value, (bytes, bytearray, memoryview)):
        return {"$bytes": bytes(value).hex()}
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


_PLAIN_TYPES = (str, int, float, bool, type(None))


def _plain_row(row: tuple[Any, ...]) -> tuple[Any, ...]:
    """Normalise driver values that are not JSON-native (dates, decimals, …); bytes stay bytes."""
    for value in row:
        if type(value) not in _PLAIN_TYPES:
            return tuple(
                v if isinstance(v, (*_PLAIN_TYPES, bytes)) else (bytes(v) if isinstance(v, (bytearray, memoryview)) else str(v))
                for v in row
            )
    return row


def _rank(value: Any) -> tuple[int, Any]:
    """Total order over mixed-type values (SQLite columns are dynamically typed)."""
    if value is None:
        return (0, 0)
    if isinstance(value, (bool, int, float)):
        return (1, value)
    if isinstance(value, str):
        return (2, value)
    if isinstance(value, bytes):
        return (3, value)
    return (4, str(value))


def _sort_key(key: tuple[Any, ...]) -> tuple[tuple[int, Any], ...]:
    return tuple(_rank(value) for value in key)


def _json_bytes(value: Any) -> Any:
    if isinstance(value, (bytes, bytearray, memoryview)):
        return {"$bytes": bytes(value).hex()}
    return str(value)


@dataclass
class TableDump:
    columns: list[str]
    pk: list[str]
    #: identity tuple → row tuple (values in ``columns`` order). Identity = primary key, or the
    #: whole row plus an occurrence index for tables without one.
    rows: dict[tuple[Any, ...], tuple[Any, ...]] = field(default_factory=dict)

    def as_dict(self, row: tuple[Any, ...]) -> dict[str, Any]:
        return {column: _plain(value) for column, value in zip(self.columns, row)}

    def pk_value(self, row: dict[str, Any]) -> Any:
        if not self.pk:
            return None
        return row[self.pk[0]] if len(self.pk) == 1 else [row[c] for c in self.pk]

    def sorted_rows(self) -> list[tuple[Any, ...]]:
        return [self.rows[key] for key in sorted(self.rows, key=_sort_key)]


def _table_layouts(db: GymDatabase) -> list[tuple[str, list[str], list[str]]]:
    """``(table, columns, primary key columns)`` for every table, sorted by name."""
    connection = db.connection
    if db.dialect == "sqlite":
        names = [row[0] for row in connection.exec_driver_sql("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
        layouts = []
        for name in sorted(names):
            info = connection.exec_driver_sql(f"PRAGMA table_info({quote_ident(name)})").fetchall()
            columns = [row[1] for row in info]
            pk = [row[1] for row in sorted((r for r in info if r[5]), key=lambda r: r[5])]
            layouts.append((name, columns, pk))
        return layouts
    inspector = inspect(connection)
    return [
        (
            name,
            [col["name"] for col in inspector.get_columns(name)],
            list(inspector.get_pk_constraint(name).get("constrained_columns") or []),
        )
        for name in sorted(inspector.get_table_names())
    ]


def dump_database(db: GymDatabase, *, for_hash: bool = False, only: set[str] | None = None) -> dict[str, TableDump]:
    """Load every table (or just ``only``). ``for_hash`` additionally includes the hashed internal tables."""
    dump: dict[str, TableDump] = {}
    for name, columns, pk in _table_layouts(db):
        if is_internal(name) and not (for_hash and name in HASHED_INTERNAL_TABLES):
            continue
        if only is not None and name not in only:
            continue
        table = TableDump(columns=columns, pk=pk)
        select = ", ".join(quote_ident(column) for column in columns)
        fetched = db.connection.exec_driver_sql(f"SELECT {select} FROM {quote_ident(name)}").fetchall()
        rows = table.rows
        if pk:
            positions = [columns.index(column) for column in pk]
            if len(positions) == 1:
                position = positions[0]
                for raw in fetched:
                    row = _plain_row(tuple(raw))
                    rows[(row[position],)] = row
            else:
                for raw in fetched:
                    row = _plain_row(tuple(raw))
                    rows[tuple(row[i] for i in positions)] = row
        else:  # no primary key: identity is the whole row (+ occurrence index for duplicates)
            seen: dict[tuple[Any, ...], int] = {}
            for raw in fetched:
                row = _plain_row(tuple(raw))
                seen[row] = seen.get(row, 0) + 1
                rows[(*row, seen[row])] = row
        dump[name] = table
    return dump


def _hash_table(digest: Any, name: str, table: TableDump) -> None:
    digest.update(b"\x00T" + name.encode("utf-8") + b"\x00" + canonical_json(table.columns).encode("utf-8") + b"\x00")
    payload = json.dumps(table.sorted_rows(), separators=(",", ":"), ensure_ascii=False, default=_json_bytes)
    digest.update(payload.encode("utf-8"))


def hash_dump(dump: dict[str, TableDump]) -> str:
    """SHA-256 over table names, column lists and rows in identity order (file layout is irrelevant)."""
    digest = hashlib.sha256()
    for name in sorted(dump):
        _hash_table(digest, name, dump[name])
    return digest.hexdigest()


def table_hashes(db: GymDatabase, *, only: set[str] | None = None) -> dict[str, str]:
    """One logical hash per table — the same ingredients as :func:`state_hash`, table by table.

    Two states are equal exactly when they have the same tables with the same hashes, so comparing
    only the tables that were written to is enough to tell whether anything changed.
    """
    hashes: dict[str, str] = {}
    for name, table in dump_database(db, for_hash=True, only=only).items():
        digest = hashlib.sha256()
        _hash_table(digest, name, table)
        hashes[name] = digest.hexdigest()
    return hashes


class ChangeTracker:
    """Notes which tables one connection writes to, so "did this call change anything?" is cheap to answer.

    It uses *temporary* triggers and a temporary note table. Both live in the connection's private
    scratch space: the database file, its schema and its state hash stay exactly as they are, and a
    write that is rolled back leaves no note. SQLite only — elsewhere (and whenever the table layout
    changed underneath it) :meth:`touched` answers ``None``, meaning "compare everything".

    The notes describe what *this connection* wrote. An environment that runs its tools somewhere else
    (a sandboxed gym: the database travels to a container and comes back as a new file) closes this
    connection on the way, so :meth:`changed` takes the database to look at now and compares
    everything whenever that is no longer the connection it watched.
    """

    NOTES = f"{INTERNAL_TABLE_PREFIX}touched"

    def __init__(self, db: GymDatabase) -> None:
        self.db = db
        self.supported = db.dialect == "sqlite"
        self._schema_version: Any = None
        if self.supported:
            try:
                self._install()
            except Exception:  # noqa: BLE001 - tracking is an optimisation; without it everything is compared
                self.supported = False

    def _install(self) -> None:
        connection = self.db.connection
        connection.exec_driver_sql(f"CREATE TEMP TABLE IF NOT EXISTS {quote_ident(self.NOTES)} (name TEXT)")
        connection.exec_driver_sql(f"DELETE FROM temp.{quote_ident(self.NOTES)}")
        for name, _columns, _pk in _table_layouts(self.db):
            if is_internal(name) and name not in HASHED_INTERNAL_TABLES:
                continue
            literal = "'" + name.replace("'", "''") + "'"
            for event in ("INSERT", "UPDATE", "DELETE"):
                trigger = quote_ident(f"{INTERNAL_TABLE_PREFIX}touch_{event.lower()}_{name}")
                # No uniqueness on the note table: a conflict there would otherwise inherit the
                # calling statement's ON CONFLICT rule and could fail the tool's own statement.
                connection.exec_driver_sql(
                    f"CREATE TEMP TRIGGER IF NOT EXISTS {trigger} AFTER {event} ON main.{quote_ident(name)} "
                    f"WHEN NOT EXISTS (SELECT 1 FROM {quote_ident(self.NOTES)} WHERE name = {literal}) "
                    f"BEGIN INSERT INTO {quote_ident(self.NOTES)} (name) VALUES ({literal}); END"
                )
        self._schema_version = connection.exec_driver_sql("PRAGMA main.schema_version").scalar()
        if connection.in_transaction():
            connection.commit()

    def touched(self) -> set[str] | None:
        """Tables written to since the tracker was created; ``None`` when that cannot be told."""
        if not self.supported:
            return None
        try:
            connection = self.db.connection
            if connection.exec_driver_sql("PRAGMA main.schema_version").scalar() != self._schema_version:
                return None
            return {row[0] for row in connection.exec_driver_sql(f"SELECT DISTINCT name FROM temp.{quote_ident(self.NOTES)}")}
        except Exception:  # noqa: BLE001
            return None

    def changed(self, before: dict[str, str], db: GymDatabase | None = None) -> bool:
        """Whether the state differs from ``before`` (per-table hashes taken when the tracker started).

        ``db`` is the database as it is served now (``environment.db``). When that is another
        connection than the watched one, the notes say nothing about it and every table is compared.
        """
        current = db if db is not None else self.db
        touched = self.touched() if current is self.db else None
        if touched is None:
            return table_hashes(current) != before
        if not touched:
            return False
        return any(table_hashes(current, only={name}).get(name) != before.get(name) for name in sorted(touched))


def state_hash(db: GymDatabase) -> str:
    """Logical content hash of a gym database (D-07)."""
    return hash_dump(dump_database(db, for_hash=True))


def diff_dumps(initial: dict[str, TableDump], final: dict[str, TableDump]) -> list[RowChange]:
    changes: list[RowChange] = []
    for name in sorted(set(initial) | set(final)):
        if is_internal(name):
            continue
        before = initial.get(name)
        after = final.get(name)
        before_rows = before.rows if before else {}
        after_rows = after.rows if after else {}
        same_layout = before is not None and after is not None and before.columns == after.columns
        touched: list[tuple[tuple[Any, ...], tuple[Any, ...] | None, tuple[Any, ...] | None]] = []
        for key, new in after_rows.items():
            old = before_rows.get(key)
            if old is None:
                touched.append((key, None, new))
            elif old != new or not same_layout:
                touched.append((key, old, new))
        for key in before_rows.keys() - after_rows.keys():
            touched.append((key, before_rows[key], None))
        touched.sort(key=lambda item: _sort_key(item[0]))
        for _key, old_raw, new_raw in touched:
            old = before.as_dict(old_raw) if before is not None and old_raw is not None else None
            new = after.as_dict(new_raw) if after is not None and new_raw is not None else None
            if old is None and new is not None:
                assert after is not None
                changes.append(RowChange(table=name, op="insert", pk=after.pk_value(new), after=new))
            elif new is None and old is not None:
                assert before is not None
                changes.append(RowChange(table=name, op="delete", pk=before.pk_value(old), before=old))
            elif old is not None and new is not None and old != new:
                assert after is not None
                changed = sorted(c for c in set(old) | set(new) if old.get(c) != new.get(c))
                changes.append(
                    RowChange(table=name, op="update", pk=after.pk_value(new), before=old, after=new, changed_columns=changed)
                )
    return changes


def compute_diff(
    initial_db: GymDatabase, final_db: GymDatabase, *, max_rows: int | None = None, with_hashes: bool = False
) -> StateDiff:
    initial = dump_database(initial_db, for_hash=True)
    final = dump_database(final_db, for_hash=True)
    changes = diff_dumps(initial, final)
    diff = StateDiff.from_changes(
        changes,
        initial_hash=hash_dump(initial) if with_hashes else None,
        final_hash=hash_dump(final) if with_hashes else None,
    )
    if max_rows is not None and len(diff.changes) > max_rows:
        diff.changes = diff.changes[:max_rows]
        diff.truncated = True
    return diff
