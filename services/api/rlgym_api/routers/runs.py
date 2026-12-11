"""Runs (spec §7, §12, §15): start, live stream, control, state inspection, history, comparison."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from rlgym_platform.context import PlatformContext
from rlgym_platform.db import utcnow
from rlgym_platform.errors import Invalid, Unavailable
from rlgym_platform.export import training
from rlgym_platform.models import User
from rlgym_platform.run_mgmt import compare, state
from rlgym_platform.run_mgmt import service as runs

from ..deps import get_platform, limited, log_action, researcher, viewer
from ..sse import format_event, last_event_id, sse_response
from .gyms import SqlBody

router = APIRouter(tags=["runs"])


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RunBody(Payload):
    task_id: str
    model_id: str
    seed: int | None = None


class ControlBody(Payload):
    action: str = Field(description="pause | resume | stop | cancel")


class RerunBody(Payload):
    mode: str = Field("frozen", description="`frozen`: the exact stored configuration. `current`: the task and model as they are now.")


class CompareBody(Payload):
    run_ids: list[str] = Field(min_length=2, max_length=4)


async def enqueue_run(platform: PlatformContext, run_id: str) -> None:
    """Hand the run to the workers. A run that cannot be queued is closed instead of staying queued forever."""
    try:
        await platform.queue.enqueue("execute_run", run_id, job_id=f"run:{run_id}")
    except Exception as exc:  # noqa: BLE001
        async with platform.session() as session:
            run = await runs.get_run(session, run_id)
            if run.status == "queued":
                run.status = "error"
                run.termination_reason = "error"
                run.error = {"code": "QUEUE_UNAVAILABLE", "message": "The job queue was not reachable, so the run never started."}
                run.finished_at = utcnow()
        raise Unavailable("The job queue is not reachable, so the run could not be started.") from exc


@router.get("/runs", summary="Run history with filters, sorting and paging")
async def list_runs(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, description="A run status, or `active` / `finished`"),
    gym_id: str | None = None,
    model_id: str | None = None,
    task_id: str | None = None,
    batch_id: str | None = None,
    difficulty: str | None = None,
    category: str | None = None,
    benchmark: str | None = None,
    provider: str | None = None,
    success: bool | None = None,
    scripted: str = Query("include", pattern="^(include|exclude|only)$"),
    since: datetime | None = None,
    until: datetime | None = None,
    sort: str = "created",
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        found = await runs.list_runs(
            session, sort=sort, page=page, page_size=page_size, q=q, status=status, gym_id=gym_id, model_id=model_id, task_id=task_id, batch_id=batch_id,
            difficulty=difficulty, category=category, benchmark=benchmark, provider=provider, success=success, scripted=scripted, since=since, until=until,
        )
        return found.to_dict(runs.serialize)


@router.post("/runs", status_code=201, summary="Start a run of a task with a model")
async def create_run(body: RunBody, request: Request, actor: User = Depends(limited("run")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        run = await runs.create_run(platform, session, actor, task_id=body.task_id, model_id=body.model_id, seed=body.seed)
        await log_action(session, request, "run.created", actor=actor, target_type="run", target_id=run.id, detail={"task_id": run.task_id, "model_id": run.model_id, "is_scripted": run.is_scripted})
        data = runs.serialize(run, full=True)
    await enqueue_run(platform, run.id)
    return data


@router.get("/runs/compare", summary="Compare 2–4 runs: configuration, aligned steps, verifiers, final state")
async def compare_runs_get(ids: list[str] = Query(..., min_length=2, max_length=4), _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await compare.compare_runs(platform, session, ids)


@router.post("/runs/compare", summary="Compare 2–4 runs (same as the GET form)")
async def compare_runs_post(body: CompareBody, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await compare.compare_runs(platform, session, body.run_ids)


@router.get("/runs/{run_id}", summary="One run: status, frozen configuration, outcome, evaluation report")
async def get_run(run_id: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return runs.serialize(await runs.get_run(session, run_id), full=True)


@router.get("/runs/{run_id}/events", summary="Persisted trajectory events after a sequence number")
async def run_events(
    run_id: str,
    after: int = Query(0, ge=0),
    limit: int = Query(1000, ge=1, le=5000),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        run = await runs.get_run(session, run_id)
        events = await runs.events_after(session, run_id, after, limit)
        return {"items": events, "last_seq": run.last_seq, "status": run.status, "has_more": bool(events) and int(events[-1]["seq"]) < run.last_seq}


@router.get("/runs/{run_id}/stream", summary="Live event stream (Server-Sent Events; resumes after Last-Event-ID)")
async def stream_run(run_id: str, request: Request, after: int | None = Query(None, ge=0), _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> StreamingResponse:
    async with platform.session() as session:
        await runs.get_run(session, run_id)  # 404 before the stream opens
    start = last_event_id(request, after)

    async def generate() -> AsyncIterator[str]:
        yield format_event(comment="stream open", retry_ms=3000)
        async for item in runs.stream(platform, run_id, start):
            kind = item["kind"]
            if kind == "event":
                yield format_event(event="step", data=item["event"], event_id=item["seq"])
            elif kind == "status":
                yield format_event(event="status", data=item["run"])
            elif kind == "ping":
                yield format_event(comment="ping")
            elif kind == "end":
                yield format_event(event="end", data={key: value for key, value in item.items() if key != "kind"})

    return sse_response(generate())


@router.post("/runs/{run_id}/control", summary="Pause, resume, stop (then evaluate) or cancel a run")
async def control_run(run_id: str, body: ControlBody, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        run = await runs.control_run(platform, session, run_id, body.action)
        await log_action(session, request, f"run.{body.action}", actor=actor, target_type="run", target_id=run_id)
        data = runs.serialize(run)
    await runs.notify(platform, run_id)
    return data


@router.post("/runs/{run_id}/rerun", status_code=201, summary="Re-run with the frozen configuration or the current one")
async def rerun(run_id: str, body: RerunBody | None = None, actor: User = Depends(limited("run")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    mode = body.mode if body else "frozen"
    if mode not in ("frozen", "current"):
        raise Invalid("mode must be frozen or current", details={"field": "mode"})
    async with platform.session() as session:
        run = await runs.rerun(platform, session, actor, run_id, mode=mode)
        data = runs.serialize(run, full=True)
    await enqueue_run(platform, run.id)
    return data


# --------------------------------------------------------------------------- state inspection
@router.get("/runs/{run_id}/state", summary="Browse the run's database (live while running, final snapshot afterwards)")
async def run_state(
    run_id: str,
    table: str | None = None,
    view: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    only_changed: bool = False,
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        return await state.run_state(platform, session, run_id, table=table, view_id=view, page=page, page_size=page_size, only_changed=only_changed)


@router.get("/runs/{run_id}/diff", summary="Row-level diff between the run's initial and current / final state")
async def run_diff(run_id: str, max_rows: int = Query(500, ge=1, le=5000), _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await state.run_diff(platform, session, run_id, max_rows=max_rows)


@router.post("/runs/{run_id}/query", summary="Read-only SQL against the run's database")
async def run_query(run_id: str, body: SqlBody, _: User = Depends(limited("sql")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await state.run_query(platform, session, run_id, body.sql)


@router.get("/runs/{run_id}/export", summary="Download the run: full record, or one training example")
async def export_run(
    run_id: str,
    format: str = Query("record", pattern="^(record|native|openai|anthropic)$"),  # noqa: A002 - query parameter name
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> Response:
    async with platform.session() as session:
        run = await runs.get_run(session, run_id)
        events = await training.run_events(session, run_id)
        if format == "record":
            import json

            from fastapi.encoders import jsonable_encoder

            payload = json.dumps(jsonable_encoder({"run": runs.serialize(run, full=True), "events": events}), indent=2)
            name = f"run-{run_id}.json"
        else:
            if run.status not in runs.TERMINAL:
                raise Invalid("Training examples can only be exported for finished runs.")
            payload = training.training_record(run, events, format).model_dump_json(exclude_none=True, indent=2)
            name = f"run-{run_id}.{format}.json"
    return Response(payload, media_type="application/json", headers={"Content-Disposition": f'attachment; filename="{name}"'})
