"""Database management (spec §19): registered databases, snapshots, browsing, read-only SQL console."""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from pydantic import BaseModel, ConfigDict, Field
from rlgym_platform.context import PlatformContext
from rlgym_platform.db_mgmt import browse, snapshots
from rlgym_platform.db_mgmt import service as databases
from rlgym_platform.errors import Invalid
from rlgym_platform.gym_mgmt import service as gyms
from rlgym_platform.models import User
from rlgym_platform.platform_mgmt import settings as platform_settings

from ..deps import admin, get_platform, limited, log_action, researcher, viewer
from ..middleware import PayloadTooLarge
from .gyms import SqlBody, read_capped

router = APIRouter()


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ConnectBody(Payload):
    name: str = Field(min_length=1, max_length=160)
    #: Either a full DSN, or the individual fields below.
    dsn: str | None = Field(None, max_length=2000)
    host: str | None = Field(None, max_length=255)
    port: int = Field(5432, ge=1, le=65535)
    database: str | None = Field(None, max_length=128)
    user: str | None = Field(None, max_length=128)
    password: str | None = Field(None, max_length=1024)
    sslmode: str | None = Field(None, max_length=20)


class SnapshotBody(Payload):
    label: str | None = Field(None, max_length=160)
    gym_id: str | None = None
    version: str | None = None


class RestoreBody(Payload):
    label: str | None = Field(None, max_length=160)
    #: Reset this existing Tool Explorer / API instance to the snapshot instead of creating a new one.
    instance_id: str | None = None


async def _save_upload(platform: PlatformContext, file: UploadFile, limit: int) -> Path:
    """Stream an upload to the data volume, refusing anything above ``limit`` bytes."""
    target = platform.settings.uploads_dir / f"db-{uuid.uuid4().hex}.upload"
    total = 0
    try:
        with target.open("wb") as out:
            while chunk := await file.read(1024 * 1024):
                total += len(chunk)
                if total > limit:
                    raise PayloadTooLarge(f"The file is larger than the {limit // (1024 * 1024)} MB limit.", details={"limit_bytes": limit})
                await asyncio.to_thread(out.write, chunk)
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return target


# --------------------------------------------------------------------------- registered databases
@router.get("/databases", tags=["databases"], summary="Registered databases")
async def list_databases(gym_id: str | None = None, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": [databases.serialize(row) for row in await databases.list_databases(session, gym_id=gym_id)], "dump_dialects": list(databases.DUMP_DIALECTS)}


@router.post("/databases/upload", tags=["databases"], status_code=201, summary="Upload a SQLite database file")
async def upload_database(
    request: Request,
    file: UploadFile = File(...),
    name: str = Form(..., min_length=1, max_length=160),
    actor: User = Depends(limited("upload")),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        max_bytes = int(await platform_settings.get_value(session, platform.settings, "max_database_upload_mb")) * 1024 * 1024
    uploaded = await _save_upload(platform, file, max_bytes)
    try:
        async with platform.session() as session:
            row = await databases.register_sqlite_upload(platform, session, actor, name=name, uploaded=uploaded, max_bytes=max_bytes)
            await log_action(session, request, "database.uploaded", actor=actor, target_type="database", target_id=row.id, detail={"name": row.name, "size_bytes": row.size_bytes})
            return databases.serialize(row)
    finally:
        uploaded.unlink(missing_ok=True)


@router.post("/databases/import", tags=["databases"], status_code=201, summary="Create a SQLite database from a SQL dump")
async def import_database(
    request: Request,
    file: UploadFile = File(..., description="SQL dump (UTF-8 text)"),
    name: str = Form(..., min_length=1, max_length=160),
    dialect: str = Form("sqlite"),
    actor: User = Depends(limited("upload")),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    data = await read_capped(file, platform.settings.max_sql_dump_mb * 1024 * 1024)
    try:
        sql = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Invalid("The SQL dump must be UTF-8 text.") from None
    async with platform.session() as session:
        row = await databases.import_sql_dump(platform, session, actor, name=name, sql=sql, dialect=dialect)
        await log_action(session, request, "database.imported", actor=actor, target_type="database", target_id=row.id, detail={"name": row.name, "dialect": dialect})
        return databases.serialize(row)


@router.post("/databases/connect", tags=["databases"], status_code=201, summary="Register an external PostgreSQL database, read-only (admin)")
async def connect_database(body: ConnectBody, request: Request, actor: User = Depends(admin), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    if body.dsn:
        dsn = body.dsn
    else:
        if not (body.host and body.database and body.user):
            raise Invalid("Provide either a DSN, or host, database and user.")
        dsn = databases.build_postgres_dsn(host=body.host, port=body.port, database=body.database, user=body.user, password=body.password or "", sslmode=body.sslmode)
    async with platform.session() as session:
        row = await databases.connect_postgres(platform, session, actor, name=body.name, dsn=dsn)
        await log_action(session, request, "database.connected", actor=actor, target_type="database", target_id=row.id, detail={"name": row.name, **(row.details or {})})
        return databases.serialize(row)


@router.get("/databases/{database_id}", tags=["databases"], summary="One database with its schema")
async def get_database(database_id: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await databases.get_database(session, database_id)
        data = databases.serialize(row)
    try:
        data["schema"] = await databases.with_handle(platform, row, lambda handle: browse.schema(handle.db))
        data["reachable"] = True
    except Exception as exc:  # noqa: BLE001 - an unreachable external database is a state to show, not a failure
        data["schema"] = None
        data["reachable"] = False
        data["error"] = getattr(exc, "message", None) or str(exc).splitlines()[0][:300]
    return data


@router.get("/databases/{database_id}/tables/{table}", tags=["databases"], summary="Rows of a table")
async def database_table(
    database_id: str,
    table: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        row = await databases.get_database(session, database_id)
    return await databases.with_handle(platform, row, lambda handle: browse.table_page(handle.db, table, page=page, page_size=page_size))


@router.post("/databases/{database_id}/query", tags=["databases"], summary="Read-only SQL console")
async def database_query(database_id: str, body: SqlBody, _: User = Depends(limited("sql")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    settings = platform.settings
    async with platform.session() as session:
        row = await databases.get_database(session, database_id)
    return await databases.with_handle(platform, row, lambda handle: browse.run_query(handle, body.sql, row_limit=settings.sql_console_row_limit, timeout_seconds=settings.sql_console_timeout_seconds))


@router.post("/databases/{database_id}/test", tags=["databases"], summary="Test the connection")
async def database_test(database_id: str, _: User = Depends(limited("db-test")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await databases.get_database(session, database_id)
    return await databases.test_connection(platform, row)


@router.get("/databases/{database_id}/compatibility", tags=["databases"], summary="Schema compatibility with a gym")
async def database_compatibility(database_id: str, gym_id: str, version: str | None = None, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await databases.get_database(session, database_id)
        package = await gyms.explorable_package(platform, session, gym_id, version)
    schema = await databases.with_handle(platform, row, lambda handle: browse.schema(handle.db))
    report = databases.compatibility(package, schema)
    facts = await gyms.template_facts(platform, package)
    report["column_gaps"] = databases.column_gaps(facts["schema"], schema) if facts.get("available") else None
    return report


@router.post("/databases/{database_id}/snapshot", tags=["databases"], status_code=201, summary="Snapshot a SQLite database so tasks can start from it")
async def snapshot_database(database_id: str, request: Request, body: SnapshotBody | None = None, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    body = body or SnapshotBody()
    async with platform.session() as session:
        row = await snapshots.snapshot_database(platform, session, actor, database_id, gym_id=body.gym_id, label=body.label)
        await log_action(session, request, "snapshot.created", actor=actor, target_type="snapshot", target_id=row.id, detail={"source": "database", "database_id": database_id})
        return snapshots.serialize(platform, row)


@router.delete("/databases/{database_id}", tags=["databases"], summary="Remove a registered database")
async def delete_database(database_id: str, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, bool]:
    async with platform.session() as session:
        row = await databases.delete_database(platform, session, database_id)
        await log_action(session, request, "database.deleted", actor=actor, target_type="database", target_id=database_id, detail={"name": row.name, "kind": row.kind})
    return {"ok": True}


# --------------------------------------------------------------------------- snapshots
@router.get("/snapshots", tags=["snapshots"], summary="Saved database snapshots")
async def list_snapshots(
    gym_id: str | None = None,
    source: str | None = None,
    q: str | None = Query(None, max_length=200),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        found = await snapshots.list_snapshots(session, gym_id=gym_id, source=source, q=q, page=page, page_size=page_size)
        return {**found.to_dict(lambda row: snapshots.serialize(platform, row)), "sources": list(snapshots.SOURCES)}


@router.get("/snapshots/compare", tags=["snapshots"], summary="Row-level diff from snapshot a to snapshot b")
async def compare_snapshots(a: str, b: str, max_rows: int = Query(500, ge=1, le=5000), _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await snapshots.compare(platform, session, a, b, max_rows=max_rows)


@router.post("/gyms/{gym_id}/snapshots", tags=["snapshots"], status_code=201, summary="Snapshot a gym's template database")
async def snapshot_template(gym_id: str, request: Request, body: SnapshotBody | None = None, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    body = body or SnapshotBody()
    async with platform.session() as session:
        row = await snapshots.snapshot_template(platform, session, actor, gym_id, body.version, body.label)
        await log_action(session, request, "snapshot.created", actor=actor, target_type="snapshot", target_id=row.id, detail={"source": "gym_template", "gym_id": gym_id})
        return snapshots.serialize(platform, row)


@router.get("/snapshots/{snapshot_id}", tags=["snapshots"], summary="One snapshot, its schema and what references it")
async def get_snapshot(snapshot_id: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await snapshots.get_snapshot(session, snapshot_id)
        data = snapshots.serialize(platform, row)
        data["references"] = await snapshots.references(session, row)
    data["schema"] = await snapshots.with_snapshot(platform, row.snapshot_hash, lambda handle: browse.schema(handle.db)) if data.get("available", True) else None
    return data


@router.get("/snapshots/{snapshot_id}/tables/{table}", tags=["snapshots"], summary="Rows of a table in a snapshot")
async def snapshot_table(
    snapshot_id: str,
    table: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        row = await snapshots.get_snapshot(session, snapshot_id)
    return await snapshots.with_snapshot(platform, row.snapshot_hash, lambda handle: browse.table_page(handle.db, table, page=page, page_size=page_size))


@router.post("/snapshots/{snapshot_id}/query", tags=["snapshots"], summary="Read-only SQL against a snapshot")
async def snapshot_query(snapshot_id: str, body: SqlBody, _: User = Depends(limited("sql")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    settings = platform.settings
    async with platform.session() as session:
        row = await snapshots.get_snapshot(session, snapshot_id)
    return await snapshots.with_snapshot(
        platform, row.snapshot_hash, lambda handle: browse.run_query(handle, body.sql, row_limit=settings.sql_console_row_limit, timeout_seconds=settings.sql_console_timeout_seconds)
    )


@router.post("/snapshots/{snapshot_id}/restore", tags=["snapshots"], status_code=201, summary="Open the snapshot as an environment instance")
async def restore_snapshot(snapshot_id: str, body: RestoreBody | None = None, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    body = body or RestoreBody()
    async with platform.session() as session:
        return await snapshots.restore_snapshot(platform, session, actor, snapshot_id, label=body.label, instance_id=body.instance_id)


@router.delete("/snapshots/{snapshot_id}", tags=["snapshots"], summary="Delete a snapshot record (the data is kept while anything references it)")
async def delete_snapshot(snapshot_id: str, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        result = await snapshots.delete_snapshot(platform, session, snapshot_id)
        await log_action(session, request, "snapshot.deleted", actor=actor, target_type="snapshot", target_id=snapshot_id, detail=result)
        return result
