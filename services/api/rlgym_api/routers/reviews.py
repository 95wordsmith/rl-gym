"""Task reviews (D-70): automatic checks of a task, with or without the opinion of a model, and their history."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from rlgym_platform.context import PlatformContext
from rlgym_platform.errors import Unavailable
from rlgym_platform.models import User
from rlgym_platform.review_mgmt import service as reviews

from ..deps import get_platform, limited, log_action, researcher, viewer

router = APIRouter(tags=["reviews"])


class ReviewBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    #: The model that gives its opinion. Left out: only the automatic checks.
    model_id: str | None = None
    #: Review this finished run of the task along with it.
    run_id: str | None = None
    #: What the reviewer should look at in particular.
    focus: str = Field("", max_length=10_000)


@router.get("/tasks/{task_id}/reviews", summary="The reviews of a task, newest first")
async def list_reviews(
    task_id: str,
    run_id: str | None = Query(None, max_length=26),
    limit: int = Query(100, ge=1, le=500),
    actor: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": await reviews.list_reviews(platform, session, actor, task_id, run_id=run_id, limit=limit)}


@router.post("/tasks/{task_id}/reviews", status_code=202, summary="Review a task, or one of its runs")
async def request_review(
    task_id: str, body: ReviewBody, request: Request, actor: User = Depends(limited("validate")), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        row = await reviews.request(platform, session, actor, task_id, model_id=body.model_id, run_id=body.run_id, focus=body.focus)
        await log_action(
            session, request, "task.review_requested", actor=actor, target_type="task", target_id=task_id, detail={"review_id": row.id, "model": row.model_label or None, "run_id": row.run_id}
        )
        review_id = row.id
    try:
        await platform.queue.enqueue("execute_review", review_id)
    except Exception as exc:  # noqa: BLE001
        async with platform.session() as session:
            await session.delete(await reviews.get_review(session, review_id))
        raise Unavailable("The job queue is not reachable, so the review could not be started.") from exc
    async with platform.session() as session:
        return await reviews.detail(platform, session, actor, review_id)


@router.get("/reviews/{review_id}", summary="One review with its checks, scores and findings")
async def get_review(review_id: str, actor: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await reviews.detail(platform, session, actor, review_id)


@router.post("/reviews/{review_id}/cancel", summary="Stop a review")
async def cancel_review(review_id: str, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        await reviews.cancel(session, actor, review_id)
        return await reviews.detail(platform, session, actor, review_id)


@router.delete("/reviews/{review_id}", status_code=204, summary="Delete a review from the history")
async def delete_review(review_id: str, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> Response:
    async with platform.session() as session:
        row = await reviews.remove(session, actor, review_id)
        await log_action(session, request, "task.review_deleted", actor=actor, target_type="task", target_id=row.task_id, detail={"review_id": review_id})
    return Response(status_code=204)
