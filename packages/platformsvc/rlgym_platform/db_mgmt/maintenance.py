"""Retention and housekeeping (spec §5 "Lifecycle"): a scheduled job and an admin action share this code."""

from __future__ import annotations

import asyncio
import logging
import shutil
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import select

from ..context import PlatformContext
from ..db import utcnow
from ..events import run_channel
from ..jobs import job
from ..models import EnvInstance, Run
from ..platform_mgmt import settings as platform_settings
from ..run_mgmt.service import refresh_batch_progress

logger = logging.getLogger("rlgym.platform.maintenance")

#: A run whose worker has not reported for this long is considered lost.
STALE_RUN_SECONDS = 180.0
_ORPHAN_GRACE_SECONDS = 6 * 3600


def _dir_size(path: Path) -> int:
    total = 0
    for file in path.rglob("*"):
        try:
            if file.is_file():
                total += file.stat().st_size
        except OSError:
            continue
    return total


def _remove_dirs(paths: list[Path]) -> tuple[int, int]:
    removed = freed = 0
    for path in paths:
        if not path.is_dir():
            continue
        size = _dir_size(path)
        try:
            shutil.rmtree(path)
        except OSError as exc:
            logger.warning("could not remove %s: %s", path, exc)
            continue
        removed += 1
        freed += size
    return removed, freed


async def reap_stale_runs(platform: PlatformContext, *, now: datetime | None = None, stale_seconds: float = STALE_RUN_SECONDS) -> list[str]:
    """Mark runs whose worker died (no heartbeat) as errored so they never stay "running" forever."""
    now = now or utcnow()
    cutoff = now - timedelta(seconds=stale_seconds)
    reaped: list[str] = []
    async with platform.session() as session:
        statement = select(Run).where(Run.status.in_(("running", "paused")))
        for run in (await session.scalars(statement)).all():
            last_seen = run.heartbeat_at or run.started_at or run.created_at
            if last_seen is None or last_seen > cutoff:
                continue
            run.status = "error"
            run.termination_reason = "error"
            run.error = {"kind": "worker_lost", "message": "The worker executing this run stopped responding; the run was closed by the platform."}
            run.finished_at = now
            reaped.append(run.id)
        await session.flush()
        for batch_id in {run_batch for run_batch in (await session.scalars(select(Run.batch_id).where(Run.id.in_(reaped)))).all() if run_batch}:
            await refresh_batch_progress(session, batch_id)
    for run_id in reaped:
        await platform.bus.publish(run_channel(run_id), {"status": "error"})
    if reaped:
        logger.warning("closed %d run(s) whose worker was lost: %s", len(reaped), ", ".join(reaped))
    return reaped


async def cleanup_expired(
    platform: PlatformContext, *, retention_days: int | None = None, explorer_ttl_hours: int | None = None, now: datetime | None = None, dry_run: bool = False
) -> dict[str, Any]:
    """Garbage-collect per-run databases past the retention window. Final-state snapshots are kept.

    Also removes Tool Explorer / API instances that have been idle beyond their TTL, instance directories
    with no database row (left behind by crashes) and abandoned upload temp files. The database copy of a chat
    session stays as long as the session does: a conversation can be taken up again after weeks.
    """
    now = now or utcnow()
    async with platform.session() as session:
        if retention_days is None:
            retention_days = int(await platform_settings.get_value(session, platform.settings, "retention_days"))
        if explorer_ttl_hours is None:
            explorer_ttl_hours = int(await platform_settings.get_value(session, platform.settings, "explorer_instance_ttl_hours"))
        run_cutoff = now - timedelta(days=retention_days)
        idle_cutoff = now - timedelta(hours=explorer_ttl_hours)

        expired: list[EnvInstance] = []
        statement = (
            select(EnvInstance, Run)
            .join(Run, Run.id == EnvInstance.run_id)
            .where(EnvInstance.kind == "run", EnvInstance.status != "deleted", Run.status.notin_(("queued", "running", "paused")))
        )
        for instance, run in (await session.execute(statement)).all():
            finished = run.finished_at or run.created_at
            if finished is not None and finished <= run_cutoff:
                expired.append(instance)
        idle = [
            instance
            for instance in (
                await session.scalars(select(EnvInstance).where(EnvInstance.kind.notin_(("run", "chat")), EnvInstance.status != "deleted"))
            ).all()
            if (instance.last_used_at or instance.created_at) <= idle_cutoff
        ]
        known = set((await session.scalars(select(EnvInstance.id).where(EnvInstance.status != "deleted"))).all())

        def orphans() -> list[Path]:
            found = []
            limit = time.time() - _ORPHAN_GRACE_SECONDS
            for directory in platform.envs.envs_dir.iterdir():
                try:
                    if directory.is_dir() and directory.name not in known and directory.stat().st_mtime < limit:
                        found.append(directory)
                except OSError:
                    continue
            return found

        orphan_dirs = await asyncio.to_thread(orphans)

        def stale_uploads() -> list[Path]:
            limit = time.time() - 24 * 3600
            return [file for file in platform.settings.uploads_dir.glob("*") if file.is_file() and file.stat().st_mtime < limit]

        upload_files = await asyncio.to_thread(stale_uploads)
        summary: dict[str, Any] = {
            "retention_days": retention_days,
            "explorer_instance_ttl_hours": explorer_ttl_hours,
            "dry_run": dry_run,
            "run_databases": len(expired),
            "idle_instances": len(idle),
            "orphan_directories": len(orphan_dirs),
            "stale_uploads": len(upload_files),
            "bytes_freed": 0,
        }
        targets = expired + idle
        if dry_run:
            # Report what a real run would free, without touching anything.
            def would_free() -> int:
                directories = [platform.envs.envs_dir / instance.id for instance in targets] + orphan_dirs
                files = sum(file.stat().st_size for file in upload_files if file.is_file())
                return sum(_dir_size(directory) for directory in directories if directory.is_dir()) + files

            summary["bytes_freed"] = await asyncio.to_thread(would_free)
            return summary

        removed, freed = await asyncio.to_thread(_remove_dirs, [platform.envs.envs_dir / instance.id for instance in targets])
        for instance in targets:
            instance.status = "deleted"
            instance.deleted_at = now
        orphan_removed, orphan_freed = await asyncio.to_thread(_remove_dirs, orphan_dirs)

        def remove_uploads() -> int:
            freed_bytes = 0
            for file in upload_files:
                try:
                    freed_bytes += file.stat().st_size
                    file.unlink()
                except OSError:
                    continue
            return freed_bytes

        summary["bytes_freed"] = freed + orphan_freed + await asyncio.to_thread(remove_uploads)
        summary["directories_removed"] = removed + orphan_removed
    logger.info("cleanup finished", extra={"summary": summary})
    return summary


@job("cleanup_expired")
async def cleanup_job(platform: PlatformContext) -> dict[str, Any]:
    reaped = await reap_stale_runs(platform)
    summary = await cleanup_expired(platform)
    summary["stale_runs_closed"] = len(reaped)
    return summary


async def storage_usage(platform: PlatformContext) -> dict[str, Any]:
    """Disk usage of the data volume by area (Settings → retention)."""

    def work() -> dict[str, Any]:
        root = platform.settings.data_dir
        areas = {
            "run_and_explorer_databases": platform.envs.envs_dir,
            "snapshots": platform.envs.store.root,
            "templates": platform.envs.templates_dir,
            "uploaded_databases": platform.settings.databases_dir,
            "installed_gyms": platform.settings.installed_gyms_dir,
        }
        usage = {name: _dir_size(path) if path.is_dir() else 0 for name, path in areas.items()}
        return {"data_dir": str(root), "bytes": usage, "total_bytes": sum(usage.values())}

    return await asyncio.to_thread(work)
