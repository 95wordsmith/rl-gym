"""Gym catalogue, documentation, tools, template databases and the registration wizard (spec §13, §17, §18)."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from rlgym_envruntime import GymPackage, GymPackageError
from rlgym_platform.context import PlatformContext
from rlgym_platform.db_mgmt import browse, snapshots
from rlgym_platform.errors import NotFound, Unavailable
from rlgym_platform.gym_mgmt import service, upload, validation
from rlgym_platform.models import Gym, User
from rlgym_platform.platform_mgmt import settings as platform_settings
from rlgym_platform.security import safe_filename

from ..deps import admin, get_platform, limited, log_action, researcher, viewer
from ..middleware import PayloadTooLarge

router = APIRouter()

EXAMPLE_GYM = "gym-package/todo_list"


class SqlBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sql: str = Field(min_length=1, max_length=20_000)


class DatabaseChoiceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    database_id: str | None = None


async def read_capped(file: UploadFile, limit: int) -> bytes:
    """Read an upload fully, refusing anything above ``limit`` bytes."""
    chunks: list[bytes] = []
    total = 0
    while chunk := await file.read(1024 * 1024):
        total += len(chunk)
        if total > limit:
            raise PayloadTooLarge(f"The file is larger than the {limit // (1024 * 1024)} MB limit.", details={"limit_bytes": limit})
        chunks.append(chunk)
    return b"".join(chunks)


# --------------------------------------------------------------------------- catalogue
@router.get("/gyms", tags=["gyms"], summary="All registered gyms with their versions")
async def list_gyms(_: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": await service.list_gyms(session)}


@router.get("/tools", tags=["gyms"], summary="Tools of every active gym (Tools module)")
async def list_all_tools(
    gym_id: str | None = None,
    q: str | None = Query(None, max_length=200),
    read_only: bool | None = None,
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    from sqlalchemy import select

    async with platform.session() as session:
        gyms = (await session.scalars(select(Gym).where(Gym.active_version.is_not(None)).order_by(Gym.name))).all()
    needle = (q or "").strip().lower()
    items: list[dict[str, Any]] = []
    for gym in gyms:
        if gym_id and gym.id != gym_id:
            continue
        try:
            package = service.resolve_package(platform, gym.id, gym.active_version)
        except NotFound:
            continue
        for tool in service.list_tools(package):
            if read_only is not None and tool["read_only"] != read_only:
                continue
            if needle and needle not in tool["name"].lower() and needle not in tool["description"].lower():
                continue
            items.append({**tool, "gym_id": gym.id, "gym_name": gym.name, "gym_version": package.version})
    return {"items": items, "total": len(items)}


@router.get("/gyms/example-package", tags=["gym registration"], summary="Download the example gym package (ZIP)")
async def example_package(_: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> Response:
    path = platform.settings.examples_dir / EXAMPLE_GYM

    def pack() -> tuple[str, bytes]:
        package = GymPackage.load(path, trusted=False)
        return f"{package.id}-{package.version}.zip", package.to_zip_bytes()

    try:
        filename, data = await asyncio.to_thread(pack)
    except (GymPackageError, OSError):
        raise NotFound("The example gym package is not available in this installation.") from None
    return Response(data, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/gyms/{gym_id}", tags=["gyms"], summary="Gym detail and generated documentation")
async def gym_detail(gym_id: str, version: str | None = None, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await service.gym_detail(platform, session, gym_id, version)


@router.get("/gyms/{gym_id}/tools", tags=["gyms"], summary="Tools of one gym version")
async def gym_tools(gym_id: str, version: str | None = None, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        package = await service.explorable_package(platform, session, gym_id, version)
    return {"gym_id": package.id, "version": package.version, "items": service.list_tools(package)}


# --------------------------------------------------------------------------- template database
@router.get("/gyms/{gym_id}/database", tags=["gyms"], summary="Schema, row counts and acting principal of the gym's template database")
async def gym_database(gym_id: str, version: str | None = None, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        package = await service.explorable_package(platform, session, gym_id, version)
    return {"gym_id": package.id, "version": package.version, **(await service.template_facts(platform, package))}


async def _with_template(platform: PlatformContext, gym_id: str, version: str | None, work: Any) -> Any:
    async with platform.session() as session:
        package = await service.explorable_package(platform, session, gym_id, version)

    def run() -> Any:
        handle = snapshots.template_handle(platform, package.id, package.version)
        try:
            return work(handle)
        finally:
            handle.close()

    return await asyncio.to_thread(run)


@router.get("/gyms/{gym_id}/database/tables/{table}", tags=["gyms"], summary="Rows of a template table")
async def gym_table(
    gym_id: str,
    table: str,
    version: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    return await _with_template(platform, gym_id, version, lambda handle: browse.table_page(handle.db, table, page=page, page_size=page_size))


@router.post("/gyms/{gym_id}/database/query", tags=["gyms"], summary="Read-only SQL against the template database")
async def gym_query(gym_id: str, body: SqlBody, version: str | None = None, _: User = Depends(limited("sql")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    settings = platform.settings
    return await _with_template(
        platform, gym_id, version, lambda handle: browse.run_query(handle, body.sql, row_limit=settings.sql_console_row_limit, timeout_seconds=settings.sql_console_timeout_seconds)
    )


@router.post("/gyms/{gym_id}/database/reset", tags=["gyms"], summary="Rebuild the template database from schema and seed (admin)")
async def reset_template(gym_id: str, request: Request, version: str | None = None, actor: User = Depends(admin), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        result = await snapshots.reset_template(platform, session, gym_id, version)
        await log_action(session, request, "gym.template_reset", actor=actor, target_type="gym", target_id=gym_id, detail={"version": result["version"]})
        return result


# --------------------------------------------------------------------------- registration wizard
@router.post("/gyms/upload", tags=["gym registration"], status_code=201, summary="Upload a gym package (ZIP)")
async def upload_gym(
    request: Request,
    file: UploadFile = File(..., description="ZIP archive with gym.json at its root"),
    name: str | None = Form(None, max_length=120),
    description: str | None = Form(None, max_length=4000),
    domain: str | None = Form(None, max_length=80),
    version: str | None = Form(None, max_length=40),
    author: str | None = Form(None, max_length=200),
    license: str | None = Form(None, max_length=80),  # noqa: A002 - form field name
    documentation: str | None = Form(None, max_length=200_000),
    instructions: str | None = Form(None, max_length=50_000),
    actor: User = Depends(limited("upload")),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        max_mb = int(await platform_settings.get_value(session, platform.settings, "max_package_upload_mb"))
    data = await read_capped(file, max_mb * 1024 * 1024)
    overrides = {
        key: value
        for key, value in {"name": name, "description": description, "domain": domain, "version": version, "author": author, "license": license, "documentation": documentation, "instructions": instructions}.items()
        if value
    }
    filename = safe_filename(file.filename or "", "package.zip")
    async with platform.session() as session:
        result = await upload.register_upload(platform, session, actor, data, overrides=overrides, filename=filename)
        await log_action(
            session, request, "gym.uploaded", actor=actor, target_type="gym", target_id=result["gym_id"],
            detail={"version": result["version"], "package_hash": result["package_hash"], "filename": filename, "size_bytes": len(data)},
        )
    return result


@router.get("/gyms/{gym_id}/versions/{version}", tags=["gym registration"], summary="One version with its validation report")
async def gym_version(gym_id: str, version: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await service.get_version_row(session, gym_id, version)
        return service.serialize_version(row, with_report=True)


@router.get("/gyms/{gym_id}/versions/{version}/tools", tags=["gym registration"], summary="Discovered tools with implementation status")
async def version_tools(gym_id: str, version: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await upload.tool_registration(platform, session, gym_id, version)


@router.get("/gyms/{gym_id}/versions/{version}/database", tags=["gym registration"], summary="Database options of a version")
async def version_database(gym_id: str, version: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await upload.database_options(platform, session, gym_id, version)


@router.post("/gyms/{gym_id}/versions/{version}/database/check", tags=["gym registration"], summary="Schema compatibility of a registered database with the gym")
async def version_database_check(gym_id: str, version: str, body: DatabaseChoiceBody, _: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    if body.database_id is None:
        raise NotFound("Choose a database to check.")
    async with platform.session() as session:
        return await upload.check_database(platform, session, gym_id, version, body.database_id)


@router.put("/gyms/{gym_id}/versions/{version}/database", tags=["gym registration"], summary="Use a registered database (or the package seed) as this version's database")
async def version_database_use(gym_id: str, version: str, body: DatabaseChoiceBody, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        result = await upload.use_database(platform, session, gym_id, version, body.database_id)
        await log_action(session, request, "gym.database_selected", actor=actor, target_type="gym", target_id=gym_id, detail={"version": version, **result["database"]})
        return result


@router.post("/gyms/{gym_id}/versions/{version}/validate", tags=["gym registration"], status_code=202, summary="Run every validation check (in the sandbox for uploaded gyms)")
async def validate_version(gym_id: str, version: str, request: Request, actor: User = Depends(limited("validate")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await validation.request_validation(platform, session, gym_id, version)
        previous = row.info.get("previous_status", "uploaded")
        data = service.serialize_version(row)
        await log_action(session, request, "gym.validation_requested", actor=actor, target_type="gym", target_id=gym_id, detail={"version": version})
    try:
        await platform.queue.enqueue("validate_gym_version", gym_id, version)
    except Exception as exc:  # noqa: BLE001 - never leave the version stuck in "validating"
        async with platform.session() as session:
            row = await service.get_version_row(session, gym_id, version)
            if row.status == "validating":
                row.status = previous
        raise Unavailable("The job queue is not reachable, so validation could not be started.") from exc
    return data


@router.post("/gyms/{gym_id}/versions/{version}/activate", tags=["gym registration"], summary="Activate a validated version (admin)")
async def activate_version(gym_id: str, version: str, request: Request, actor: User = Depends(admin), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await upload.activate(platform, session, gym_id, version)
        await log_action(session, request, "gym.activated", actor=actor, target_type="gym", target_id=gym_id, detail={"version": version, "package_hash": row.package_hash})
        data = service.serialize_version(row)
    # Oracle tasks registered on activation still need their own validation before they count as validated.
    try:
        from rlgym_platform.task_mgmt.validation import revalidate_stale

        data["tasks_queued_for_validation"] = len(await revalidate_stale(platform, gym_id=gym_id))
    except Exception:  # noqa: BLE001 - activation succeeded; the tasks simply stay "not validated"
        data["tasks_queued_for_validation"] = 0
    return data


@router.post("/gyms/{gym_id}/versions/{version}/archive", tags=["gym registration"], summary="Archive an active version (admin)")
async def archive_version(gym_id: str, version: str, request: Request, actor: User = Depends(admin), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await upload.archive(platform, session, gym_id, version)
        await log_action(session, request, "gym.archived", actor=actor, target_type="gym", target_id=gym_id, detail={"version": version})
        return service.serialize_version(row)


@router.delete("/gyms/{gym_id}/versions/{version}", tags=["gym registration"], summary="Delete a version that was never activated (admin)")
async def delete_version(gym_id: str, version: str, request: Request, actor: User = Depends(admin), platform: PlatformContext = Depends(get_platform)) -> dict[str, bool]:
    async with platform.session() as session:
        await upload.delete_version(platform, session, gym_id, version)
        await log_action(session, request, "gym.version_deleted", actor=actor, target_type="gym", target_id=gym_id, detail={"version": version})
    return {"ok": True}
