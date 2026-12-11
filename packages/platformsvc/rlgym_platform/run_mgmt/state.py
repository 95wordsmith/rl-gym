"""Read-only inspection of a run's environment state (spec §13 "Environment state panel", §5 "State diff").

While the run executes this reads the live per-run database through a read-only connection; after the
retention window has removed that database, the content-addressed final snapshot is used instead.
"""

from __future__ import annotations

import asyncio
from typing import Any

from rlgym_envruntime import DbHandle, open_sqlite
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db_mgmt import browse
from ..db_mgmt.instances import browse_state
from ..errors import NotFound
from ..gym_mgmt.service import resolve_package
from ..models import Run
from .service import ACTIVE, get_run


def _open_state(platform: PlatformContext, run: Run) -> tuple[DbHandle, str]:
    """Read-only handle on the best available copy of the run's state, and where it came from."""
    if run.env_instance_id and platform.envs.exists(run.env_instance_id):
        path = platform.envs.db_path(run.env_instance_id)
        if path.is_file():
            return open_sqlite(path, read_only=True), ("live" if run.status in ACTIVE else "run_database")
    if run.final_state_hash and platform.envs.store.exists(run.final_state_hash):
        return platform.envs.store.open(run.final_state_hash), "final_snapshot"
    if run.status == "queued":
        raise NotFound("The run has not started yet, so it has no environment state.")
    raise NotFound("The state of this run is no longer stored (its database was garbage-collected and no final snapshot exists).")


async def run_state(
    platform: PlatformContext,
    session: AsyncSession,
    run_id: str,
    *,
    table: str | None = None,
    view_id: str | None = None,
    page: int = 1,
    page_size: int = 50,
    only_changed: bool = False,
) -> dict[str, Any]:
    run = await get_run(session, run_id)
    package = resolve_package(platform, run.gym_id, run.gym_version)

    def work() -> dict[str, Any]:
        handle, source = _open_state(platform, run)
        try:
            data = browse_state(
                platform, handle.db, package, run.initial_state_hash, table=table, view_id=view_id, page=page, page_size=page_size, only_changed=only_changed
            )
        finally:
            handle.close()
        data["source"] = source
        return data

    return await asyncio.to_thread(work)


async def run_diff(platform: PlatformContext, session: AsyncSession, run_id: str, *, max_rows: int = 500) -> dict[str, Any]:
    """Full row-level diff of the run's state against its initial snapshot, computed on demand."""
    run = await get_run(session, run_id)
    if not run.initial_state_hash or not platform.envs.store.exists(run.initial_state_hash):
        raise NotFound("The initial-state snapshot of this run is not available.")

    def work() -> dict[str, Any]:
        handle, source = _open_state(platform, run)
        try:
            initial = platform.envs.store.open(run.initial_state_hash)
            try:
                from rlgym_envruntime import compute_diff

                diff = compute_diff(initial.db, handle.db, max_rows=max_rows)
            finally:
                initial.close()
        finally:
            handle.close()
        data = diff.model_dump(mode="json")
        data["initial_hash"] = run.initial_state_hash
        data["final_hash"] = run.final_state_hash
        data["source"] = source
        return data

    return await asyncio.to_thread(work)


async def run_query(platform: PlatformContext, session: AsyncSession, run_id: str, sql: str) -> dict[str, Any]:
    """Read-only SQL against the run's state (same guard, row limit and timeout as the SQL console)."""
    run = await get_run(session, run_id)

    def work() -> dict[str, Any]:
        handle, source = _open_state(platform, run)
        try:
            result = browse.run_query(
                handle, sql, row_limit=platform.settings.sql_console_row_limit, timeout_seconds=platform.settings.sql_console_timeout_seconds
            )
        finally:
            handle.close()
        result["source"] = source
        return result

    return await asyncio.to_thread(work)
