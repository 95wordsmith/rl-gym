"""Health, platform status, runtime settings, audit log, storage and retention."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from rlgym_platform.context import PlatformContext
from rlgym_platform.db_mgmt import maintenance
from rlgym_platform.models import User
from rlgym_platform.platform_mgmt import audit
from rlgym_platform.platform_mgmt import settings as platform_settings
from sqlalchemy import text

from ..deps import admin, get_platform, log_action, viewer

router = APIRouter()

#: Written by the worker (see ``rlgym_worker``); present while at least one worker is alive.
WORKER_HEALTH_KEY = "rlgym:worker:health"


class CleanupBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dry_run: bool = False
    retention_days: int | None = Field(None, ge=0, le=3650)


async def _database_ok(platform: PlatformContext) -> bool:
    try:
        async with platform.engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False


async def _redis_ok(platform: PlatformContext) -> bool | None:
    if platform.redis is None:
        return None
    try:
        return bool(await platform.redis.ping())
    except Exception:  # noqa: BLE001
        return False


@router.get("/health", tags=["system"], summary="Liveness probe")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready", tags=["system"], summary="Readiness probe (database and Redis reachable)")
async def ready(platform: PlatformContext = Depends(get_platform)) -> JSONResponse:
    database, redis = await _database_ok(platform), await _redis_ok(platform)
    ok = database and redis is not False
    return JSONResponse({"status": "ok" if ok else "unavailable", "database": database, "redis": redis}, status_code=200 if ok else 503)


@router.get("/system/status", tags=["system"], summary="What is configured and reachable (queue, workers, sandbox)")
async def status(_: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    settings = platform.settings
    redis = await _redis_ok(platform)
    workers: bool | None = None
    if platform.queue.backend == "arq" and redis:
        try:
            workers = bool(await platform.redis.exists(WORKER_HEALTH_KEY))
        except Exception:  # noqa: BLE001
            workers = None
    elif platform.queue.backend == "inline":
        workers = True
    if platform.sandbox is None:
        sandbox: dict[str, Any] = {
            "configured": False,
            "available": False,
            "detail": "No sandbox is configured: uploaded gyms and Python verifiers cannot run.",
        }
    else:
        sandbox = await platform.sandbox.status()
    return {
        "environment": settings.env,
        "database": {"ok": await _database_ok(platform), "engine": "sqlite" if settings.effective_database_url.startswith("sqlite") else "postgresql", "development_fallback": settings.uses_fallback_database},
        "redis": {"ok": redis, "used": platform.redis is not None},
        "queue": {"backend": platform.queue.backend, "workers_alive": workers, "worker_concurrency": settings.worker_concurrency},
        "sandbox": sandbox,
        "gyms": {"loaded": len(platform.registry.list()), "load_errors": platform.registry.load_errors},
        "limits": {"max_batch_concurrency": settings.max_batch_concurrency, "sql_console_row_limit": settings.sql_console_row_limit, "sql_console_timeout_seconds": settings.sql_console_timeout_seconds},
    }


# --------------------------------------------------------------------------- settings
@router.get("/settings", tags=["settings"], summary="Runtime settings and their allowed ranges")
async def get_settings_values(_: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return {"values": await platform_settings.get_all(session, platform.settings), "schema": platform_settings.describe()}


@router.patch("/settings", tags=["settings"], summary="Change runtime settings (admin)")
async def update_settings(changes: dict[str, Any], request: Request, actor: User = Depends(admin), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        values = await platform_settings.update(session, platform.settings, changes, actor)
        await log_action(session, request, "settings.updated", actor=actor, target_type="settings", detail={"changes": changes})
    request.app.state.upload_limits.invalidate()
    return {"values": values, "schema": platform_settings.describe()}


# --------------------------------------------------------------------------- audit
@router.get("/audit", tags=["settings"], summary="Audit log (admin)")
async def audit_log(
    action: str | None = Query(None, max_length=80, description="Action prefix, e.g. `auth.` or `gym.activated`"),
    actor: str | None = Query(None, max_length=320, description="User id or email"),
    target_type: str | None = Query(None, max_length=40),
    since: datetime | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    _: User = Depends(admin),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        entries = await audit.list_entries(session, action=action, actor=actor, target_type=target_type, since=since, page=page, page_size=page_size)
        return entries.to_dict(audit.serialize)


# --------------------------------------------------------------------------- storage and retention
@router.get("/system/storage", tags=["system"], summary="Disk usage of the data volume by area")
async def storage(_: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    usage = await maintenance.storage_usage(platform)
    usage.pop("data_dir", None)  # server paths are not shown to clients
    async with platform.session() as session:
        usage["retention_days"] = await platform_settings.get_value(session, platform.settings, "retention_days")
    return usage


@router.post("/system/cleanup", tags=["system"], summary="Run the retention clean-up now (admin)")
async def cleanup(body: CleanupBody, request: Request, actor: User = Depends(admin), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    reaped = [] if body.dry_run else await maintenance.reap_stale_runs(platform)
    summary = await maintenance.cleanup_expired(platform, retention_days=body.retention_days, dry_run=body.dry_run)
    summary["stale_runs_closed"] = len(reaped)
    if not body.dry_run:
        async with platform.session() as session:
            await log_action(session, request, "system.cleanup", actor=actor, detail=summary)
    return summary
