"""Gym catalogue, documentation, tools, seed databases, tool tests and the registration wizard (spec §13, §17-§19)."""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from rlgym_envruntime import GymPackage, GymPackageError
from rlgym_platform.context import PlatformContext
from rlgym_platform.db_mgmt import browse, snapshots
from rlgym_platform.db_mgmt import seeds as seed_service
from rlgym_platform.errors import Forbidden, NotFound, Unavailable
from rlgym_platform.gym_mgmt import context as context_service
from rlgym_platform.gym_mgmt import handover, service, system_messages, tooltests, upload, validation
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


class DefaultSeedBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    #: The seed database that "the gym's default database" means from now on. ``null`` = the package's own default.
    seed_id: str | None = Field(None, max_length=80)


class SystemMessageBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    #: The text new tasks and chats start from. ``null`` = go back to the one the gym ships.
    content: str | None = Field(None, max_length=system_messages.MAX_CHARS)


class PrincipalBody(BaseModel):
    """Who the agent acts as: a user of the gym's database, optionally with other context values."""

    model_config = ConfigDict(extra="forbid")

    #: ``<table>:<primary key>`` of the user.
    user_ref: str = Field(max_length=200)
    #: Role to act in (default: the user's own role).
    role: str | None = Field(None, max_length=80)
    #: Fields of the user's row that the tools see with another value, e.g. ``{"org_id": "…"}``.
    context: dict[str, str | int | float | bool | None] | None = None


class ContextPreviewBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seed_id: str | None = Field(None, max_length=80)
    #: ``null`` = the default of the database.
    principal: PrincipalBody | None = None


class ToolTestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    #: Run the cases as this user / with these context values instead of the database's default.
    principal: PrincipalBody | None = None

    #: Test against this seed database (default: the gym's default one).
    seed_id: str | None = Field(None, max_length=80)
    #: Test against every seed database of the gym.
    all_seeds: bool = False
    #: Only run the cases of these tools.
    tools: list[str] | None = Field(None, max_length=500)
    #: Only run these cases.
    case_ids: list[str] | None = Field(None, max_length=2000)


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


async def save_upload(platform: PlatformContext, file: UploadFile, limit: int, prefix: str = "db") -> Path:
    """Stream an upload to the data volume, refusing anything above ``limit`` bytes. The caller deletes the file."""
    target = platform.settings.uploads_dir / f"{prefix}-{uuid.uuid4().hex}.upload"
    target.parent.mkdir(parents=True, exist_ok=True)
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


@router.get("/gyms/{gym_id}/tools/{tool_name}/samples", tags=["gyms"], summary="Ready-made arguments for a tool, with values from a seed database")
async def gym_tool_samples(
    gym_id: str,
    tool_name: str,
    version: str | None = None,
    seed_id: str | None = Query(None, max_length=80),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        package = await service.explorable_package(platform, session, gym_id, version)
    return await service.seed_tool_samples(platform, package, tool_name, seed_id)


@router.get("/gyms/{gym_id}/system-message", tags=["gyms"], summary="The system message that new tasks and chats of this gym start from")
async def get_system_message(gym_id: str, version: str | None = None, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        package = await service.explorable_package(platform, session, gym_id, version)
        return await system_messages.describe(session, package)


@router.put("/gyms/{gym_id}/system-message", tags=["gyms"], summary="Change the gym's default system message, or restore the one it ships")
async def set_system_message(
    gym_id: str, body: SystemMessageBody, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    """Existing tasks and chats keep the text they were saved with."""
    async with platform.session() as session:
        package = await service.explorable_package(platform, session, gym_id, None)
        result = await system_messages.save(session, package, body.content, actor)
        await log_action(session, request, "gym.system_message_changed", actor=actor, target_type="gym", target_id=gym_id, detail={"source": result["source"]})
    return result


# --------------------------------------------------------------------------- template database
@router.get("/gyms/{gym_id}/handover", tags=["gyms"], summary="Download a gym as one ZIP to hand over: starting database, schema, tools and description")
async def gym_handover(
    gym_id: str,
    request: Request,
    version: str | None = None,
    seed_id: str | None = Query(None, max_length=80, description="Seed database to hand over (default: the gym's default one)"),
    parts: str | None = Query(None, max_length=80, description="Comma-separated: database, schema, tools, docs (default: all)"),
    secrets: str = Query("hidden", pattern="^(hidden|kept)$", description="hidden: columns the gym marks as private are blanked; kept: the exact file (admin)"),
    actor: User = Depends(researcher),
    platform: PlatformContext = Depends(get_platform),
) -> Response:
    """Columns a gym marks as private are blanked unless an administrator asks for the exact file (D-111)."""
    wanted = handover.read_parts(parts)
    if secrets == "kept" and actor.role != "admin":
        raise Forbidden("Only an administrator can download the database with its private columns.")
    async with platform.session() as session:
        package = await service.explorable_package(platform, session, gym_id, version)
        message = (await system_messages.describe(session, package))["content"]
    filename, data, manifest = await asyncio.to_thread(handover.build, platform, package, seed_id=seed_id, parts=wanted, secrets=secrets, system_message=message)
    async with platform.session() as session:
        detail = {"version": package.version, "seed": (manifest.get("database") or {}).get("seed_id"), "parts": wanted, "private_columns": secrets, "bytes": len(data)}
        await log_action(session, request, "gym.handover.download", actor=actor, target_type="gym", target_id=package.id, detail=detail)
    return Response(data, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/gyms/{gym_id}/database", tags=["gyms"], summary="Schema, row counts and acting principal of one of the gym's seed databases")
async def gym_database(
    gym_id: str,
    version: str | None = None,
    seed_id: str | None = Query(None, max_length=80, description="Seed database to describe (default: the gym's default one)"),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        package = await service.explorable_package(platform, session, gym_id, version)
    return {"gym_id": package.id, "version": package.version, **(await service.template_facts(platform, package, seed_id))}


async def _with_template(platform: PlatformContext, gym_id: str, version: str | None, work: Any, seed_id: str | None = None) -> Any:
    async with platform.session() as session:
        package = await service.explorable_package(platform, session, gym_id, version)

    def run() -> Any:
        handle = snapshots.template_handle(platform, package.id, package.version, seed_id)
        try:
            return work(handle)
        finally:
            handle.close()

    return await asyncio.to_thread(run)


@router.get("/gyms/{gym_id}/database/tables/{table}", tags=["gyms"], summary="Rows of a table of a seed database")
async def gym_table(
    gym_id: str,
    table: str,
    version: str | None = None,
    seed_id: str | None = Query(None, max_length=80),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    return await _with_template(platform, gym_id, version, lambda handle: browse.table_page(handle.db, table, page=page, page_size=page_size), seed_id)


@router.post("/gyms/{gym_id}/database/query", tags=["gyms"], summary="Read-only SQL against a seed database")
async def gym_query(
    gym_id: str,
    body: SqlBody,
    version: str | None = None,
    seed_id: str | None = Query(None, max_length=80),
    _: User = Depends(limited("sql")),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    settings = platform.settings
    return await _with_template(
        platform,
        gym_id,
        version,
        lambda handle: browse.run_query(handle, body.sql, row_limit=settings.sql_console_row_limit, timeout_seconds=settings.sql_console_timeout_seconds),
        seed_id,
    )


@router.post("/gyms/{gym_id}/database/reset", tags=["gyms"], summary="Reset seed databases: rebuild them from schema and seed (admin)")
async def reset_template(
    gym_id: str,
    request: Request,
    version: str | None = None,
    seed_id: str | None = Query(None, max_length=80, description="Reset only this seed database (default: the gym's default one)"),
    all_seeds: bool = Query(False, description="Reset every seed database of the gym"),
    actor: User = Depends(admin),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        result = await snapshots.reset_template(platform, session, gym_id, version, seed_id=seed_id, all_seeds=all_seeds)
        await log_action(
            session, request, "gym.template_reset", actor=actor, target_type="gym", target_id=gym_id,
            detail={"version": result["version"], "seeds": [entry["seed_id"] for entry in result["seeds"]], "failed": result["failed"]},
        )
        return result


# --------------------------------------------------------------------------- seed databases
async def _seed_limit(platform: PlatformContext) -> int:
    async with platform.session() as session:
        return int(await platform_settings.get_value(session, platform.settings, "max_database_upload_mb")) * 1024 * 1024


@router.get("/gyms/{gym_id}/seeds", tags=["seed databases"], summary="Seed databases of a gym: the ones it ships and the ones uploaded")
async def list_seeds(gym_id: str, version: str | None = None, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await seed_service.list_seeds(platform, session, gym_id, version)


@router.post("/gyms/{gym_id}/seeds/check", tags=["seed databases"], summary="Check whether a file fits the gym's schema (nothing is stored)")
async def check_seed(
    gym_id: str,
    file: UploadFile = File(..., description="SQL script of INSERT statements, or a SQLite database file"),
    version: str | None = Form(None, max_length=40),
    initial_time: str | None = Form(None, max_length=40),
    acting_user_ref: str | None = Form(None, max_length=200),
    acting_role: str | None = Form(None, max_length=80),
    _: User = Depends(limited("upload")),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    limit = await _seed_limit(platform)
    uploaded = await save_upload(platform, file, limit, "seed")
    try:
        async with platform.session() as session:
            return await seed_service.check_upload(
                platform, session, gym_id, version, uploaded=uploaded, initial_time=initial_time,
                acting_user_ref=acting_user_ref, acting_role=acting_role, max_bytes=limit,
            )
    finally:
        uploaded.unlink(missing_ok=True)


@router.post("/gyms/{gym_id}/seeds", tags=["seed databases"], status_code=201, summary="Add a seed database by uploading a file that fits the gym's schema")
async def upload_seed(
    gym_id: str,
    request: Request,
    file: UploadFile = File(..., description="SQL script of INSERT statements, or a SQLite database file"),
    seed_id: str | None = Form(None, max_length=80, description="Short id (letters, digits, - and _). Derived from the name when left out."),
    name: str = Form("", max_length=160),
    description: str = Form("", max_length=4000),
    version: str | None = Form(None, max_length=40),
    initial_time: str | None = Form(None, max_length=40, description="Start time of episodes on this database (ISO 8601). Default: the gym's."),
    acting_user_ref: str | None = Form(None, max_length=200, description="User the agent acts as, <table>:<primary key>. Default: the gym's rule."),
    acting_role: str | None = Form(None, max_length=80),
    make_default: bool = Form(False),
    actor: User = Depends(limited("upload")),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    if make_default and actor.role != "admin":
        raise Forbidden("Choosing a gym's default seed database requires the admin role.", details={"required_role": "admin", "role": actor.role})
    limit = await _seed_limit(platform)
    filename = safe_filename(file.filename or "", "seed.sql")
    uploaded = await save_upload(platform, file, limit, "seed")
    try:
        async with platform.session() as session:
            result = await seed_service.upload_seed(
                platform, session, actor, gym_id, version, uploaded=uploaded, filename=filename, seed_id=seed_id, name=name,
                description=description, initial_time=initial_time, acting_user_ref=acting_user_ref, acting_role=acting_role, max_bytes=limit,
            )
            if make_default:
                await seed_service.set_default(platform, session, gym_id, result["id"])
                result["default"] = True
            await log_action(
                session, request, "gym.seed_uploaded", actor=actor, target_type="gym", target_id=gym_id,
                detail={"seed_id": result["id"], "name": result["name"], "filename": filename, "rows": result["check"].get("total_rows"), "default": make_default},
            )
        if make_default:
            result["tasks_queued_for_validation"] = await _revalidate_default_tasks(platform, gym_id)
        return result
    finally:
        uploaded.unlink(missing_ok=True)


async def _revalidate_default_tasks(platform: PlatformContext, gym_id: str) -> int:
    """After the gym's default database changed: tasks that start from "the default" were proven on other data.

    Their validation no longer counts (see ``effective_validation``); this queues the new one. Called
    after the change has been committed, so the jobs see it.
    """
    from rlgym_platform.task_mgmt.validation import revalidate_stale

    try:
        return len(await revalidate_stale(platform, gym_id=gym_id))
    except Exception:  # noqa: BLE001 - e.g. the queue is unreachable: the tasks show "not validated" and are picked up at the next start
        return 0


@router.put("/gyms/{gym_id}/default-seed", tags=["seed databases"], summary="Choose the gym's default seed database (admin)")
async def set_default_seed(gym_id: str, body: DefaultSeedBody, request: Request, actor: User = Depends(admin), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        result = await seed_service.set_default(platform, session, gym_id, body.seed_id)
        await log_action(session, request, "gym.default_seed_changed", actor=actor, target_type="gym", target_id=gym_id, detail={"seed_id": result["default_seed_id"]})
    result["tasks_queued_for_validation"] = await _revalidate_default_tasks(platform, gym_id)
    return result


@router.post("/gyms/{gym_id}/seeds/reset", tags=["seed databases"], summary="Reset every seed database of a gym (admin)")
async def reset_all_seeds(gym_id: str, request: Request, version: str | None = None, actor: User = Depends(admin), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        result = await seed_service.reset(platform, session, gym_id, version, all_seeds=True)
        await log_action(
            session, request, "gym.template_reset", actor=actor, target_type="gym", target_id=gym_id,
            detail={"version": result["version"], "seeds": [entry["seed_id"] for entry in result["seeds"]], "failed": result["failed"]},
        )
        return result


@router.get("/gyms/{gym_id}/seeds/{seed_id}", tags=["seed databases"], summary="One seed database: facts, tables with row counts, tasks that use it")
async def seed_detail(gym_id: str, seed_id: str, version: str | None = None, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await seed_service.seed_detail(platform, session, gym_id, seed_id, version)


@router.post("/gyms/{gym_id}/seeds/{seed_id}/reset", tags=["seed databases"], summary="Reset one seed database: rebuild it from its seed file (admin)")
async def reset_seed(gym_id: str, seed_id: str, request: Request, version: str | None = None, actor: User = Depends(admin), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        result = await seed_service.reset(platform, session, gym_id, version, seed_id=seed_id)
        await log_action(session, request, "gym.template_reset", actor=actor, target_type="gym", target_id=gym_id, detail={"version": result["version"], "seeds": [seed_id], "failed": 0})
        return result


@router.delete("/gyms/{gym_id}/seeds/{seed_id}", tags=["seed databases"], summary="Delete an uploaded seed database (admin)")
async def delete_seed(gym_id: str, seed_id: str, request: Request, actor: User = Depends(admin), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        result = await seed_service.delete_seed(platform, session, gym_id, seed_id)
        await log_action(session, request, "gym.seed_deleted", actor=actor, target_type="gym", target_id=gym_id, detail={"seed_id": seed_id})
    if result["was_default"]:  # the gym is back on its own default database
        result["tasks_queued_for_validation"] = await _revalidate_default_tasks(platform, gym_id)
    return result


# --------------------------------------------------------------------------- tool tests
# --------------------------------------------------------------------------- context: who the agent acts as
@router.get("/gyms/{gym_id}/context", tags=["context"], summary="What the gym's tools take from the acting user, the values that exist, and the default of a seed database")
async def gym_context(
    gym_id: str,
    version: str | None = None,
    seed_id: str | None = Query(None, max_length=80),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        return await context_service.describe(platform, session, gym_id, version, seed_id)


@router.get("/gyms/{gym_id}/context/users", tags=["context"], summary="Users of a seed database the agent can act as")
async def gym_context_users(
    gym_id: str,
    version: str | None = None,
    seed_id: str | None = Query(None, max_length=80),
    q: str = Query("", max_length=120, description="Part of a name, e-mail address or id"),
    field: str | None = Query(None, max_length=64, description="Only users with this value in a context field …"),
    value: str | None = Query(None, max_length=500, description="… namely this one"),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        return await context_service.users(platform, session, gym_id, version=version, seed_id=seed_id, q=q, field=field, value=value, limit=limit, offset=offset)


@router.post("/gyms/{gym_id}/context/preview", tags=["context"], summary="Who a context resolves to and how many records its tools can reach (nothing is stored)")
async def gym_context_preview(
    gym_id: str,
    body: ContextPreviewBody,
    version: str | None = None,
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        return await context_service.preview(
            platform, session, gym_id, version=version, seed_id=body.seed_id, principal=body.principal.model_dump() if body.principal else None
        )


@router.put("/gyms/{gym_id}/context/default", tags=["context"], summary="Choose who episodes on a seed database act as by default, or clear the choice (admin)")
async def set_context_default(
    gym_id: str, body: ContextPreviewBody, request: Request, actor: User = Depends(admin), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        result = await context_service.set_default(platform, session, gym_id, seed_id=body.seed_id, principal=body.principal.model_dump() if body.principal else None)
        await log_action(
            session, request, "gym.context_default_changed", actor=actor, target_type="gym", target_id=gym_id,
            detail={"seed_id": result["seed_id"], "context": result["configured"]},
        )
    # Tasks that start from this database without naming a user were proven with the other context.
    result["tasks_queued_for_validation"] = await _revalidate_default_tasks(platform, gym_id)
    return result


@router.get("/gyms/{gym_id}/tool-tests", tags=["tool tests"], summary="Test cases per tool and the last test result of every seed database")
async def tool_test_overview(gym_id: str, version: str | None = None, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await tooltests.overview(platform, session, gym_id, version)


@router.get("/gyms/{gym_id}/tool-tests/report", tags=["tool tests"], summary="Full report of the last complete test run against one seed database")
async def tool_test_report(
    gym_id: str,
    seed_id: str | None = Query(None, max_length=80),
    version: str | None = None,
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        return await tooltests.last_report(platform, session, gym_id, seed_id, version)


@router.post("/gyms/{gym_id}/tool-tests", tags=["tool tests"], summary="Run the gym's tools against a seed database using its tool test cases")
async def run_tool_tests(
    gym_id: str,
    body: ToolTestBody,
    request: Request,
    version: str | None = None,
    actor: User = Depends(limited("validate")),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        result = await tooltests.run(
            platform, session, actor, gym_id, version, seed_id=body.seed_id, all_seeds=body.all_seeds, tools=body.tools, case_ids=body.case_ids,
            principal=body.principal.model_dump() if body.principal else None,
        )
        await log_action(
            session, request, "gym.tools_tested", actor=actor, target_type="gym", target_id=gym_id,
            detail={"version": result["version"], "seeds": [report["seed_id"] for report in result["reports"]], "ok": result["ok"], **{k: result["totals"][k] for k in ("cases", "passed", "failed", "skipped")}},
        )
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
