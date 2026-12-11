"""Registered databases: uploaded SQLite files, imported SQL dumps, external PostgreSQL connections.

Connection strings are encrypted at rest and never returned to a client or written to a log.
"""

from __future__ import annotations

import asyncio
import ipaddress
import os
import shutil
import sqlite3
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlsplit

import sqlglot
from rlgym_envruntime import DbHandle, GymPackage, open_sqlite
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlglot.errors import SqlglotError

from ..context import PlatformContext
from ..db import new_id
from ..errors import Conflict, Invalid, NotFound
from ..models import Database, User
from ..security import UploadRejected, check_sqlite_file
from . import browse

SQLITE_KINDS = ("sqlite_upload", "sql_dump")
DUMP_DIALECTS = ("sqlite", "postgres", "mysql")
_IMPORT_TIMEOUT_SECONDS = 120.0
_BLOCKED_HOSTS = {"169.254.169.254", "metadata.google.internal", "100.100.100.200"}


# --------------------------------------------------------------------------- lookup
async def get_database(session: AsyncSession, database_id: str) -> Database:
    row = await session.get(Database, database_id)
    if row is None:
        raise NotFound(f"Database {database_id!r} was not found.")
    return row


async def list_databases(session: AsyncSession, *, gym_id: str | None = None) -> list[Database]:
    statement = select(Database).order_by(Database.created_at.desc(), Database.id.desc())
    if gym_id:
        statement = statement.where(Database.gym_id == gym_id)
    return list((await session.scalars(statement)).all())


def file_path(platform: PlatformContext, row: Database) -> Path:
    if row.kind not in SQLITE_KINDS or not row.file_name:
        raise Invalid("This database is not a SQLite file.")
    return platform.settings.databases_dir / row.file_name


def open_handle(platform: PlatformContext, row: Database) -> DbHandle:
    """Read-only handle. Blocking: call from a worker thread."""
    if row.kind in SQLITE_KINDS:
        path = file_path(platform, row)
        if not path.is_file():
            raise NotFound("The database file is missing from the data volume.")
        handle = open_sqlite(path, read_only=True)
        handle.connection.exec_driver_sql("PRAGMA trusted_schema = OFF")
        return handle
    if not row.dsn_encrypted:
        raise Invalid("This database has no stored connection.")
    return browse.open_postgres_readonly(platform.box.decrypt(row.dsn_encrypted), timeout_seconds=platform.settings.sql_console_timeout_seconds)


async def with_handle(platform: PlatformContext, row: Database, work: Any) -> Any:
    """Run ``work(handle)`` in a thread with a read-only handle that is always closed."""

    def run() -> Any:
        handle = open_handle(platform, row)
        try:
            return work(handle)
        finally:
            handle.close()

    return await asyncio.to_thread(run)


def serialize(row: Database) -> dict[str, Any]:
    return {
        "id": row.id,
        "name": row.name,
        "kind": row.kind,
        "engine": "postgresql" if row.kind == "postgres" else "sqlite",
        "gym_id": row.gym_id,
        "details": row.details,
        "size_bytes": row.size_bytes,
        "table_count": row.table_count,
        "status": row.status,
        "usable_as_initial_state": row.kind in SQLITE_KINDS,
        "created_at": row.created_at,
    }


def _clean_name(name: str) -> str:
    name = name.strip()
    if not name:
        raise Invalid("A name is required.", details={"field": "name"})
    return name[:160]


# --------------------------------------------------------------------------- SQLite upload
async def register_sqlite_upload(
    platform: PlatformContext, session: AsyncSession, actor: User | None, *, name: str, uploaded: Path, max_bytes: int
) -> Database:
    """Register an uploaded SQLite file (already written to ``uploaded`` inside the data volume)."""
    name = _clean_name(name)
    try:
        facts = await asyncio.to_thread(check_sqlite_file, uploaded, max_bytes=max_bytes)
    except UploadRejected as exc:
        uploaded.unlink(missing_ok=True)
        raise Invalid("The upload was rejected: " + "; ".join(exc.problems), details={"problems": exc.problems}) from exc
    database_id = new_id()
    file_name = f"{database_id}.sqlite"
    await asyncio.to_thread(shutil.move, str(uploaded), str(platform.settings.databases_dir / file_name))
    row = Database(
        id=database_id,
        name=name,
        kind="sqlite_upload",
        file_name=file_name,
        size_bytes=facts["size_bytes"],
        table_count=facts["tables"],
        details={"foreign_key_violations": facts["foreign_key_violations"]},
        created_by=actor.id if actor else None,
    )
    session.add(row)
    await session.flush()
    return row


# --------------------------------------------------------------------------- SQL dump import
def _split_statements(sql: str, dialect: str) -> tuple[list[str], list[str]]:
    """Statements translated to the SQLite dialect, plus notes about what was skipped."""
    notes: list[str] = []
    if dialect == "sqlite":
        return [sql], notes
    statements: list[str] = []
    try:
        parsed = sqlglot.parse(sql, read=dialect, error_level=sqlglot.ErrorLevel.IGNORE)
    except SqlglotError as exc:
        raise Invalid(f"The dump could not be parsed as {dialect} SQL: {str(exc).splitlines()[0]}") from exc
    skipped = 0
    for expression in parsed:
        if expression is None:
            continue
        if expression.key in ("command", "set", "use", "transaction", "commit", "grant", "comment", "alter", "copy"):
            skipped += 1
            continue
        try:
            statements.append(expression.sql(dialect="sqlite"))
        except SqlglotError:
            skipped += 1
    if skipped:
        notes.append(
            f"{skipped} statement(s) without a SQLite equivalent were skipped (session settings, ownership, COPY data blocks, ALTER)."
        )
    return statements, notes


def _authorizer(action: int, arg1: str | None, arg2: str | None, _db: str | None, _trigger: str | None) -> int:
    if action in (sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH):
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_PRAGMA and (arg1 or "").lower() not in ("foreign_keys", "encoding", "user_version", "table_info", "index_list"):
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in ("load_extension", "readfile", "writefile", "edit", "fts3_tokenizer"):
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def _import_dump(dest: Path, statements: list[str], max_bytes: int) -> dict[str, Any]:
    """Execute a SQL dump into a brand-new private SQLite file under an authorizer, a deadline and a size cap."""
    dest.unlink(missing_ok=True)
    connection = sqlite3.connect(dest)
    deadline = time.monotonic() + _IMPORT_TIMEOUT_SECONDS
    state = {"reason": ""}

    def progress() -> int:
        if time.monotonic() > deadline:
            state["reason"] = f"the import exceeded {_IMPORT_TIMEOUT_SECONDS:g} seconds"
            return 1
        try:
            if os.path.getsize(dest) > max_bytes:
                state["reason"] = f"the imported database exceeds {max_bytes} bytes"
                return 1
        except OSError:
            pass
        return 0

    errors: list[str] = []
    try:
        connection.execute("PRAGMA synchronous = OFF")
        connection.set_authorizer(_authorizer)
        connection.set_progress_handler(progress, 50_000)
        for statement in statements:
            try:
                connection.executescript(statement)
            except sqlite3.Error as exc:
                if state["reason"]:
                    raise UploadRejected(state["reason"]) from exc
                if "not authorized" in str(exc).lower():
                    raise UploadRejected(f"the dump contains a statement that is not allowed (ATTACH, PRAGMA, extension loading): {exc}") from exc
                errors.append(str(exc))
                if len(statements) == 1:
                    raise UploadRejected(f"the dump is not valid SQLite SQL: {exc}") from exc
        connection.commit()
        tables = connection.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()[0]
    finally:
        connection.close()
    if not tables:
        raise UploadRejected("the dump created no tables" + (f" (first error: {errors[0]})" if errors else ""))
    return {"tables": int(tables), "statement_errors": errors[:10], "statement_error_count": len(errors)}


async def import_sql_dump(
    platform: PlatformContext, session: AsyncSession, actor: User | None, *, name: str, sql: str, dialect: str = "sqlite"
) -> Database:
    """Create a SQLite database from a SQL dump. Non-SQLite dialects are translated best-effort with sqlglot."""
    name = _clean_name(name)
    if dialect not in DUMP_DIALECTS:
        raise Invalid(f"dialect must be one of {', '.join(DUMP_DIALECTS)}", details={"field": "dialect"})
    if not sql.strip():
        raise Invalid("The SQL dump is empty.")
    database_id = new_id()
    file_name = f"{database_id}.sqlite"
    dest = platform.settings.databases_dir / file_name
    max_bytes = platform.settings.max_database_upload_mb * 1024 * 1024

    def work() -> dict[str, Any]:
        statements, notes = _split_statements(sql, dialect)
        facts = _import_dump(dest, statements, max_bytes)
        checked = check_sqlite_file(dest, max_bytes=max_bytes)
        return {**facts, **checked, "notes": notes}

    try:
        facts = await asyncio.to_thread(work)
    except UploadRejected as exc:
        dest.unlink(missing_ok=True)
        raise Invalid("The SQL dump was rejected: " + "; ".join(exc.problems), details={"problems": exc.problems}) from exc
    except Invalid:
        dest.unlink(missing_ok=True)
        raise
    row = Database(
        id=database_id,
        name=name,
        kind="sql_dump",
        file_name=file_name,
        size_bytes=facts["size_bytes"],
        table_count=facts["tables"],
        details={
            "source_dialect": dialect,
            "notes": facts["notes"],
            "statement_error_count": facts["statement_error_count"],
            "statement_errors": facts["statement_errors"],
        },
        created_by=actor.id if actor else None,
    )
    session.add(row)
    await session.flush()
    return row


# --------------------------------------------------------------------------- PostgreSQL connection
def build_postgres_dsn(*, host: str, port: int, database: str, user: str, password: str, sslmode: str | None = None) -> str:
    dsn = f"postgresql://{quote(user, safe='')}:{quote(password, safe='')}@{host}:{int(port)}/{quote(database, safe='')}"
    return f"{dsn}?sslmode={sslmode}" if sslmode else dsn


def _dsn_details(dsn: str) -> dict[str, Any]:
    parts = urlsplit(browse.normalize_postgres_dsn(dsn).replace("postgresql+psycopg://", "postgresql://"))
    host = (parts.hostname or "").lower()
    if not host or not parts.path.strip("/"):
        raise Invalid("The connection needs a host and a database name.", details={"field": "dsn"})
    blocked = host in _BLOCKED_HOSTS
    try:
        blocked = blocked or ipaddress.ip_address(host).is_link_local
    except ValueError:
        pass
    if blocked:
        raise Invalid("This host is not allowed.", details={"field": "host"})
    return {"host": host, "port": parts.port or 5432, "database": unquote(parts.path.strip("/")), "user": unquote(parts.username or "")}


async def connect_postgres(platform: PlatformContext, session: AsyncSession, actor: User | None, *, name: str, dsn: str) -> Database:
    """Register an external PostgreSQL database after a real (read-only) connection test."""
    name = _clean_name(name)
    details = _dsn_details(dsn)

    def probe() -> int:
        handle = browse.open_postgres_readonly(dsn, timeout_seconds=platform.settings.sql_console_timeout_seconds)
        try:
            return len(browse.schema(handle.db, with_counts=False)["tables"])
        finally:
            handle.close()

    tables = await asyncio.to_thread(probe)
    row = Database(
        name=name,
        kind="postgres",
        dsn_encrypted=platform.box.encrypt(dsn.strip()),
        details=details,
        table_count=tables,
        created_by=actor.id if actor else None,
    )
    session.add(row)
    await session.flush()
    return row


async def test_connection(platform: PlatformContext, row: Database) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        tables = await with_handle(platform, row, lambda handle: len(browse.schema(handle.db, with_counts=False)["tables"]))
    except Exception as exc:  # noqa: BLE001 - reported to the user, never raised
        return {"ok": False, "message": getattr(exc, "message", None) or str(exc).splitlines()[0]}
    return {"ok": True, "tables": tables, "latency_ms": round((time.perf_counter() - started) * 1000, 1), "message": ""}


# --------------------------------------------------------------------------- association with gyms
def compatibility(package: GymPackage, schema: dict[str, Any]) -> dict[str, Any]:
    """Schema compatibility of a database with a gym: its ``required_tables`` and the template's columns."""
    present = {table["name"]: {column["name"] for column in table["columns"]} for table in schema["tables"]}
    required = list(package.manifest.database.required_tables)
    missing = [table for table in required if table not in present]
    return {
        "gym_id": package.id,
        "gym_version": package.version,
        "engine_matches": schema.get("engine", "sqlite") == package.manifest.database.engine,
        "required_tables": required,
        "missing_tables": missing,
        "compatible": not missing,
    }


def column_gaps(template_schema: dict[str, Any], schema: dict[str, Any]) -> list[dict[str, Any]]:
    """Columns the gym's own template has that the candidate database lacks (the tools expect them)."""
    present = {table["name"]: {column["name"] for column in table["columns"]} for table in schema["tables"]}
    gaps = []
    for table in template_schema["tables"]:
        if table["name"] not in present:
            continue
        missing = [column["name"] for column in table["columns"] if column["name"] not in present[table["name"]]]
        if missing:
            gaps.append({"table": table["name"], "missing_columns": missing})
    return gaps


async def delete_database(platform: PlatformContext, session: AsyncSession, database_id: str) -> Database:
    from ..models import Task

    row = await get_database(session, database_id)
    used_by = [
        task.id
        for task in (await session.scalars(select(Task).where(Task.archived.is_(False)))).all()
        if (task.definition.get("initial_state") or {}).get("database_id") == database_id
    ]
    if used_by:
        raise Conflict(f"This database is the initial state of {len(used_by)} task(s).", details={"task_ids": used_by[:20]})
    if row.kind in SQLITE_KINDS and row.file_name:
        (platform.settings.databases_dir / row.file_name).unlink(missing_ok=True)
    await session.delete(row)
    await session.flush()
    return row
