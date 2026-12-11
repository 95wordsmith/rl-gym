"""Rollouts and benchmarks (spec §11, §16): batches of task × model × repeat runs with consistency metrics."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from rlgym_platform.context import PlatformContext
from rlgym_platform.errors import Unavailable
from rlgym_platform.events import batch_channel
from rlgym_platform.export import results as result_export
from rlgym_platform.export import training
from rlgym_platform.models import Batch, User
from rlgym_platform.platform_mgmt import settings as platform_settings
from rlgym_platform.rollouts import service as rollouts
from rlgym_platform.run_mgmt import service as runs

from ..deps import get_platform, limited, log_action, researcher, viewer
from ..sse import format_event, sse_response

router = APIRouter(tags=["rollouts"])

_POLL_SECONDS = 2.0
_HEARTBEAT_SECONDS = 15.0


class BatchBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field("", max_length=200)
    #: Either explicit tasks or a benchmark (a named task set).
    task_ids: list[str] | None = Field(None, max_length=2000)
    benchmark: str | None = Field(None, max_length=120)
    model_ids: list[str] = Field(min_length=1, max_length=50)
    repeats: int = Field(1, ge=1, le=rollouts.MAX_REPEATS)
    concurrency: int | None = Field(None, ge=1, le=64)
    seed_mode: str = "increment"
    #: Only for explicit task lists; benchmarks always require validated tasks.
    allow_unvalidated: bool = False


@router.get("/benchmarks", summary="Benchmarks (named task sets) with their validation state")
async def list_benchmarks(_: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": await rollouts.list_benchmarks(platform, session)}


@router.get("/batches", summary="Batches, newest first")
async def list_batches(
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        found = await rollouts.list_batches(session, status=status, page=page, page_size=page_size)
        counts = await rollouts.status_counts(session, [batch.id for batch in found.items])
        return found.to_dict(lambda batch: rollouts.serialize(batch, counts.get(batch.id)))


@router.post("/batches", status_code=201, summary="Start a batch: tasks × models × repeats")
async def create_batch(body: BatchBody, request: Request, actor: User = Depends(limited("batch")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        concurrency = body.concurrency or int(await platform_settings.get_value(session, platform.settings, "default_batch_concurrency"))
        batch = await rollouts.create_batch(
            platform, session, actor, name=body.name, task_ids=body.task_ids, benchmark=body.benchmark, model_ids=body.model_ids,
            repeats=body.repeats, concurrency=concurrency, seed_mode=body.seed_mode, allow_unvalidated=body.allow_unvalidated,
        )
        await log_action(session, request, "batch.created", actor=actor, target_type="batch", target_id=batch.id, detail={"name": batch.name, "total_runs": batch.total_runs})
        data = rollouts.serialize(batch)
    try:
        await platform.queue.enqueue("execute_batch", batch.id, job_id=f"batch:{batch.id}")
    except Exception as exc:  # noqa: BLE001 - close the batch instead of leaving it queued forever
        async with platform.session() as session:
            await rollouts.cancel_batch(platform, session, batch.id)
        raise Unavailable("The job queue is not reachable, so the batch could not be started.") from exc
    return data


@router.get("/batches/{batch_id}", summary="One batch with progress")
async def get_batch(batch_id: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        batch = await rollouts.get_batch(session, batch_id)
        counts = await rollouts.status_counts(session, [batch_id])
        return rollouts.serialize(batch, counts.get(batch_id))


@router.get("/batches/{batch_id}/results", summary="Metrics so far: success rate, pass@k, pass^k, breakdowns, verifier failures")
async def batch_results(batch_id: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await rollouts.results(platform, session, batch_id)


@router.post("/batches/{batch_id}/cancel", summary="Cancel a batch (finished runs keep their results)")
async def cancel_batch(batch_id: str, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        batch, touched = await rollouts.cancel_batch(platform, session, batch_id)
        await log_action(session, request, "batch.cancelled", actor=actor, target_type="batch", target_id=batch_id, detail={"runs_affected": len(touched)})
        counts = await rollouts.status_counts(session, [batch_id])
        data = rollouts.serialize(batch, counts.get(batch_id))
    await rollouts.notify(platform, batch_id, touched)
    return data


@router.get("/batches/{batch_id}/stream", summary="Live batch progress (Server-Sent Events)")
async def stream_batch(batch_id: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> StreamingResponse:
    async with platform.session() as session:
        await rollouts.get_batch(session, batch_id)

    async def generate() -> AsyncIterator[str]:
        yield format_event(comment="stream open", retry_ms=3000)
        last: Any = None
        idle = 0.0
        async with platform.bus.subscribe(batch_channel(batch_id)) as subscription:
            while True:
                async with platform.sessions() as session:
                    batch = await session.get(Batch, batch_id)
                    if batch is None:
                        yield format_event(event="end", data={"reason": "not_found"})
                        return
                    counts = (await rollouts.status_counts(session, [batch_id])).get(batch_id, {})
                    data = rollouts.serialize(batch, counts)
                fingerprint = (data["status"], tuple(sorted(counts.items())))
                if fingerprint != last:
                    last = fingerprint
                    idle = 0.0
                    yield format_event(event="progress", data=data)
                if data["status"] not in rollouts.ACTIVE:
                    yield format_event(event="end", data={"reason": data["status"]})
                    return
                # The bus only wakes this loop up early; the poll keeps it correct if a notification is missed.
                if not await subscription.wait(_POLL_SECONDS):
                    idle += _POLL_SECONDS
                    if idle >= _HEARTBEAT_SECONDS:
                        idle = 0.0
                        yield format_event(comment="ping")

    return sse_response(generate())


@router.get("/batches/{batch_id}/export", summary="Export batch results: CSV / JSON run table, or training JSONL")
async def export_batch(
    batch_id: str,
    format: str = Query("csv", pattern="^(csv|json|jsonl)$"),  # noqa: A002 - query parameter name
    training_format: str = Query("native", pattern="^(native|openai|anthropic)$"),
    success_only: bool = False,
    include_scripted: bool = True,
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> Response:
    async with platform.session() as session:
        await rollouts.get_batch(session, batch_id)
        if format != "jsonl":
            records = await runs.load_records(session, with_verifiers=True, batch_id=batch_id)
            rows = [result_export.run_row(record) for record in records]
    disposition = {"Content-Disposition": f'attachment; filename="batch-{batch_id}.{format}"'}
    if format == "jsonl":
        lines = training.iter_jsonl(platform, fmt=training_format, batch_id=batch_id, success_only=success_only, include_scripted=include_scripted)
        return StreamingResponse(lines, media_type="application/x-ndjson", headers=disposition)
    if format == "csv":
        return StreamingResponse(result_export.csv_lines(rows, result_export.RUN_COLUMNS), media_type="text/csv; charset=utf-8", headers=disposition)
    from fastapi.encoders import jsonable_encoder
    from fastapi.responses import JSONResponse

    return JSONResponse(jsonable_encoder({"batch_id": batch_id, "runs": rows}), headers=disposition)
