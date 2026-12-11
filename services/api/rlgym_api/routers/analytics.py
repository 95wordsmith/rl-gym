"""Dashboard, analytics and exports (spec §4.7, §11, §16, §20). Every number comes from stored runs."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response, StreamingResponse
from rlgym_platform.analytics import service as analytics
from rlgym_platform.context import PlatformContext
from rlgym_platform.export import results as result_export
from rlgym_platform.export import training
from rlgym_platform.models import User
from rlgym_platform.platform_mgmt import settings as platform_settings

from ..deps import get_platform, limited, viewer

router = APIRouter()


async def _include_scripted(platform: PlatformContext, requested: bool | None) -> bool:
    """Scripted (testing-only) runs are excluded unless asked for, or enabled by default in Settings."""
    if requested is not None:
        return requested
    async with platform.session() as session:
        return bool(await platform_settings.get_value(session, platform.settings, "include_scripted_by_default"))


def _filters(
    gym_id: str | None = None,
    model_id: str | None = None,
    task_id: str | None = None,
    benchmark: str | None = None,
    difficulty: str | None = None,
    category: str | None = None,
    batch_id: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> dict[str, Any]:
    return {"gym_id": gym_id, "model_id": model_id, "task_id": task_id, "benchmark": benchmark, "difficulty": difficulty, "category": category, "batch_id": batch_id, "since": since, "until": until}


@router.get("/dashboard", tags=["analytics"], summary="Dashboard: totals, recent activity, success over time")
async def dashboard(
    include_scripted: bool | None = None,
    days: int = Query(30, ge=1, le=365),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    scripted = await _include_scripted(platform, include_scripted)
    async with platform.session() as session:
        return await analytics.dashboard(platform, session, include_scripted=scripted, days=days)


@router.get("/analytics", tags=["analytics"], summary="Breakdowns by model, gym, difficulty, category, task; tool usage; verifier failures")
async def get_analytics(
    include_scripted: bool | None = None,
    filters: dict[str, Any] = Depends(_filters),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    scripted = await _include_scripted(platform, include_scripted)
    async with platform.session() as session:
        return await analytics.analytics(platform, session, include_scripted=scripted, **filters)


@router.get("/analytics/export", tags=["exports"], summary="Export one analytics table as CSV or JSON")
async def export_analytics(
    section: str = Query(..., description=" | ".join(analytics.EXPORT_SECTIONS)),
    format: str = Query("csv", pattern="^(csv|json)$"),  # noqa: A002 - query parameter name
    include_scripted: bool | None = None,
    filters: dict[str, Any] = Depends(_filters),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> Response:
    scripted = await _include_scripted(platform, include_scripted)
    async with platform.session() as session:
        rows = await analytics.export_section(platform, session, section, include_scripted=scripted, **filters)
    disposition = {"Content-Disposition": f'attachment; filename="{section}.{format}"'}
    if format == "csv":
        return StreamingResponse(result_export.csv_lines(rows), media_type="text/csv; charset=utf-8", headers=disposition)
    return JSONResponse(jsonable_encoder({"section": section, "include_scripted": scripted, "rows": rows}), headers=disposition)


def _training_filters(
    success_only: bool = False,
    min_reward: float | None = Query(None, ge=0, le=1),
    evaluated_only: bool = True,
    include_scripted: bool = False,
    model_id: str | None = None,
    gym_id: str | None = None,
    task_id: str | None = None,
    benchmark: str | None = None,
    batch_id: str | None = None,
    run_ids: list[str] | None = Query(None, max_length=1000),
    since: datetime | None = None,
    until: datetime | None = None,
) -> dict[str, Any]:
    return {
        "success_only": success_only, "min_reward": min_reward, "evaluated_only": evaluated_only, "include_scripted": include_scripted, "model_id": model_id,
        "gym_id": gym_id, "task_id": task_id, "benchmark": benchmark, "batch_id": batch_id, "run_ids": run_ids, "since": since, "until": until,
    }


@router.get("/exports/training/count", tags=["exports"], summary="How many runs a training export with these filters would contain")
async def training_export_count(filters: dict[str, Any] = Depends(_training_filters), _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return {"count": await training.count(session, **filters), "formats": list(training.FORMATS)}


@router.get("/exports/training", tags=["exports"], summary="Training-data export (JSONL, spec §4.7): one record per finished run")
async def training_export(
    format: str = Query("native", pattern="^(native|openai|anthropic)$"),  # noqa: A002 - query parameter name
    limit: int | None = Query(None, ge=1, le=100_000),
    filters: dict[str, Any] = Depends(_training_filters),
    _: User = Depends(limited("export", "viewer")),
    platform: PlatformContext = Depends(get_platform),
) -> StreamingResponse:
    lines = training.iter_jsonl(platform, fmt=format, limit=limit, **filters)
    return StreamingResponse(lines, media_type="application/x-ndjson", headers={"Content-Disposition": f'attachment; filename="training-{format}.jsonl"'})
