"""Execution of a batch inside a worker: its runs execute with a per-batch concurrency limit (spec §11)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from sqlalchemy import select

from ..context import PlatformContext
from ..db import utcnow
from ..events import batch_channel, run_channel
from ..jobs import job
from ..models import Batch, Run
from ..run_mgmt.execute import execute_run
from ..run_mgmt.service import refresh_batch_progress

logger = logging.getLogger("rlgym.platform.batches")


async def _cancel_requested(platform: PlatformContext, batch_id: str) -> bool:
    async with platform.sessions() as session:
        return (await session.scalar(select(Batch.control).where(Batch.id == batch_id))) == "cancel"


async def _cancel_queued(platform: PlatformContext, batch_id: str) -> list[str]:
    cancelled: list[str] = []
    async with platform.session() as session:
        for run in (await session.scalars(select(Run).where(Run.batch_id == batch_id, Run.status == "queued"))).all():
            run.status = "cancelled"
            run.control = "cancel"
            run.termination_reason = "cancelled"
            run.finished_at = utcnow()
            cancelled.append(run.id)
        await session.flush()
        await refresh_batch_progress(session, batch_id)
    for run_id in cancelled:
        await platform.bus.publish(run_channel(run_id), {"status": "cancelled"})
    return cancelled


@job("execute_batch")
async def execute_batch(platform: PlatformContext, batch_id: str) -> dict[str, Any] | None:
    """Run every queued run of the batch. Safe to re-deliver: finished runs are skipped."""
    async with platform.session() as session:
        batch = await session.get(Batch, batch_id)
        if batch is None or batch.status not in ("queued", "running"):
            return None
        concurrency = max(1, int((batch.config or {}).get("concurrency") or platform.settings.worker_concurrency))
        batch.status = "running"
        batch.started_at = batch.started_at or utcnow()
        run_ids = list((await session.scalars(select(Run.id).where(Run.batch_id == batch_id, Run.status == "queued").order_by(Run.id))).all())
    await platform.bus.publish(batch_channel(batch_id), {"status": "running"})
    logger.info("batch started", extra={"batch_id": batch_id, "runs": len(run_ids), "concurrency": concurrency})

    slots = asyncio.Semaphore(concurrency)
    error: str | None = None

    async def one(run_id: str) -> None:
        async with slots:
            if await _cancel_requested(platform, batch_id):
                return
            # ``execute_run`` records every failure on the run itself; it only raises on worker shutdown.
            await execute_run(platform, run_id)
            await platform.bus.publish(batch_channel(batch_id), {"run_id": run_id})

    try:
        results = await asyncio.gather(*(one(run_id) for run_id in run_ids), return_exceptions=True)
        crashes = [result for result in results if isinstance(result, Exception)]
        if crashes:
            error = f"{len(crashes)} run(s) could not be executed: {type(crashes[0]).__name__}: {crashes[0]}"
            logger.error("batch %s: %s", batch_id, error)
    finally:
        cancelled = await _cancel_requested(platform, batch_id)
        if cancelled:
            await asyncio.shield(_cancel_queued(platform, batch_id))

        async def finish() -> str:
            async with platform.session() as session:
                batch = await session.get(Batch, batch_id)
                assert batch is not None
                await refresh_batch_progress(session, batch_id)
                remaining = await session.scalar(
                    select(Run.id).where(Run.batch_id == batch_id, Run.status.in_(("queued", "running", "paused"))).limit(1)
                )
                if remaining is not None and not cancelled:
                    # The worker is shutting down mid-batch: leave the batch active so a redelivered job resumes it.
                    return batch.status
                batch.status = "cancelled" if cancelled else "completed"
                batch.finished_at = utcnow()
                batch.error = error
                return batch.status

        status = await asyncio.shield(finish())
        await platform.bus.publish(batch_channel(batch_id), {"status": status})
        logger.info("batch finished", extra={"batch_id": batch_id, "status": status})
    return {"batch_id": batch_id, "status": status}
