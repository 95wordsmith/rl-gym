"""Task reviews: requesting, reading and removing them (D-70). The work itself is done in ``execute``."""

from __future__ import annotations

from typing import Any

from rlgym_core import TaskDefinition
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from ..context import PlatformContext
from ..db import utcnow
from ..errors import Conflict, Forbidden, Invalid, NotFound
from ..model_mgmt.service import default_context_window, usable_model
from ..models import Run, Task, TaskReview, User
from ..run_mgmt.service import ACTIVE as ACTIVE_RUN
from ..run_mgmt.service import get_run
from ..task_mgmt import service as tasks
from .checks import Check, definition_of_run, identity
from .reviewer import MIN_CONTEXT, Answer

ACTIVE = ("queued", "running")
MAX_FOCUS_CHARS = 2_000


async def _version(platform: PlatformContext, session: AsyncSession, definition: TaskDefinition) -> tuple[str, str]:
    """``(identity, package hash)``: what a review is valid for."""
    pinned, package = await tasks.pin_definition(platform, session, definition.model_copy(deep=True))
    return identity(pinned), package.package_hash


async def present_version(platform: PlatformContext, session: AsyncSession, row: Task) -> tuple[str, str] | None:
    try:
        return await _version(platform, session, tasks.definition_of(row))
    except Exception:  # noqa: BLE001 - the gym is gone or the definition no longer parses: no review is up to date
        return None


# --------------------------------------------------------------------------- requesting
async def request(
    platform: PlatformContext,
    session: AsyncSession,
    actor: User,
    task_id: str,
    *,
    model_id: str | None = None,
    run_id: str | None = None,
    focus: str = "",
) -> TaskReview:
    """Queue a review of a saved task, or of one of its runs together with the task as that run used it."""
    task = await tasks.get_task(session, task_id)
    definition = tasks.definition_of(task)
    if run_id is not None:
        run = await get_run(session, run_id)
        if run.task_id != task.id:
            raise Invalid("This run belongs to another task.", details={"field": "run_id"})
        if run.status in ACTIVE_RUN:
            raise Conflict("This run has not finished yet. Review it when it is done.")
        definition = definition_of_run(run)
    entry = await usable_model(session, model_id) if model_id else None
    if entry is not None and (window := default_context_window(entry)) is not None and window < MIN_CONTEXT:
        raise Invalid(
            f"The context window of {entry.display_name!r} ({window:,} tokens) is too small to read a task. At least {MIN_CONTEXT:,} are needed.",
            details={"field": "model_id"},
        )
    focus = focus.strip()
    if len(focus) > MAX_FOCUS_CHARS:
        raise Invalid(f"The remark can have at most {MAX_FOCUS_CHARS:,} characters.", details={"field": "focus"})
    twin = select(TaskReview.id).where(
        TaskReview.task_id == task.id,
        TaskReview.status.in_(ACTIVE),
        TaskReview.run_id.is_(None) if run_id is None else TaskReview.run_id == run_id,
        TaskReview.model_id.is_(None) if model_id is None else TaskReview.model_id == model_id,
    )
    if await session.scalar(twin.limit(1)):
        raise Conflict("The same review is already under way.")
    definition_hash, package_hash = await _version(platform, session, definition)
    row = TaskReview(
        task_id=task.id,
        run_id=run_id,
        definition_hash=definition_hash,
        package_hash=package_hash,
        model_id=entry.id if entry else None,
        model_label=f"{entry.provider}/{entry.model_identifier}" if entry else "",
        model_display_name=entry.display_name if entry else "",
        config={"definition": definition.model_dump(mode="json"), "focus": focus},
        created_by=actor.id,
    )
    session.add(row)
    await session.flush()
    return row


# --------------------------------------------------------------------------- the verdict
def conclude(checks: list[Check], answer: Answer | None) -> tuple[str, list[str]]:
    """``(verdict, reasons)``.

    Only a check can call a task not valid: that is proven. The opinion of a model can ask for attention, never more.
    """
    failed = [f"{check.label}: {_lower(check.detail)}" for check in checks if check.status == "fail"]
    doubts = [f"{check.label}: {_lower(check.detail)}" for check in checks if check.status in ("warn", "skip")]
    if answer is not None:
        doubts += [f"{score.label}: {score.score} of 5. {score.reason}".strip() for score in answer.scores if score.score <= 2]
        doubts += [finding.problem for finding in answer.findings if finding.severity == "high"]
        if answer.run is not None and answer.run.verdict in ("too_strict", "too_lenient"):
            how = "too strictly" if answer.run.verdict == "too_strict" else "too leniently"
            doubts.append(f"The run was judged {how}: {answer.run.explanation}".rstrip(": "))
    if failed:
        return "not_valid", failed + doubts
    return ("needs_attention", doubts) if doubts else ("ready", [])


def _lower(text: str) -> str:
    return text[:1].lower() + text[1:] if text[1:2].islower() else text


# --------------------------------------------------------------------------- reading
async def get_review(session: AsyncSession, review_id: str) -> TaskReview:
    row = await session.get(TaskReview, review_id)
    if row is None:
        raise NotFound(f"Review {review_id!r} was not found.")
    return row


def may_change(row: TaskReview, actor: User) -> bool:
    return actor.role == "admin" or (actor.role != "viewer" and row.created_by == actor.id)


def serialize(row: TaskReview, actor: User, *, present: tuple[str, str] | None, owner: str | None = None) -> dict[str, Any]:
    report = row.report or {}
    states = [check["status"] for check in report.get("checks") or []]
    answer = report.get("answer") or {}
    return {
        "id": row.id,
        "task_id": row.task_id,
        "run_id": row.run_id,
        "model_id": row.model_id,
        "model_label": row.model_label,
        "model_display_name": row.model_display_name,
        "status": row.status,
        #: While it is running: ``checks`` or ``model``.
        "stage": report.get("stage"),
        "verdict": row.verdict,
        "score": row.score,
        "checks": {state: states.count(state) for state in ("pass", "warn", "fail", "skip", "info")},
        "findings": len(answer.get("findings") or []),
        #: The task or its gym has changed since: the result says nothing about the present version.
        "outdated": present != (row.definition_hash, row.package_hash),
        "tokens_in": row.tokens_in,
        "tokens_out": row.tokens_out,
        "estimated_cost": row.estimated_cost,
        "duration_ms": row.duration_ms,
        "error": row.error,
        "created_at": row.created_at,
        "started_at": row.started_at,
        "finished_at": row.finished_at,
        "created_by": row.created_by,
        "created_by_name": owner,
        "can_change": may_change(row, actor),
    }


async def list_reviews(
    platform: PlatformContext, session: AsyncSession, actor: User, task_id: str, *, run_id: str | None = None, limit: int = 100
) -> list[dict[str, Any]]:
    """The history of a task's reviews, newest first."""
    task = await tasks.get_task(session, task_id)
    present = await present_version(platform, session, task)
    statement = (
        select(TaskReview, User.name)
        .outerjoin(User, User.id == TaskReview.created_by)
        .options(defer(TaskReview.config))
        .where(TaskReview.task_id == task_id)
        .order_by(TaskReview.id.desc())
        .limit(limit)
    )
    if run_id is not None:
        statement = statement.where(TaskReview.run_id == run_id)
    return [serialize(row, actor, present=present, owner=owner) for row, owner in (await session.execute(statement)).all()]


async def detail(platform: PlatformContext, session: AsyncSession, actor: User, review_id: str) -> dict[str, Any]:
    row = await get_review(session, review_id)
    task = await session.get(Task, row.task_id)
    present = await present_version(platform, session, task) if task is not None else None
    owner = await session.scalar(select(User.name).where(User.id == row.created_by)) if row.created_by else None
    run = await session.get(Run, row.run_id) if row.run_id else None
    return {
        **serialize(row, actor, present=present, owner=owner),
        "report": row.report,
        "focus": row.config.get("focus") or "",
        "definition": row.config.get("definition"),
        #: The exact words the reviewing model was sent.
        "shown": row.config.get("shown"),
        "task": {"id": task.id, "name": task.name} if task is not None else None,
        "run": {"id": run.id, "success": run.success, "status": run.status, "model_id": run.model_id, "model_display_name": run.model_display_name} if run else None,
    }


async def last_reviews(platform: PlatformContext, session: AsyncSession, rows: list[Task]) -> dict[str, dict[str, Any]]:
    """The latest finished review of each task, for lists."""
    if not rows:
        return {}
    newest = (
        select(func.max(TaskReview.id))
        .where(TaskReview.task_id.in_([row.id for row in rows]), TaskReview.status == "completed")
        .group_by(TaskReview.task_id)
    )
    statement = select(TaskReview).options(defer(TaskReview.config), defer(TaskReview.report)).where(TaskReview.id.in_(newest))
    found = {review.task_id: review for review in (await session.scalars(statement)).all()}
    result = {}
    for row in rows:
        if (review := found.get(row.id)) is not None:
            present = await present_version(platform, session, row)
            result[row.id] = {
                "id": review.id,
                "verdict": review.verdict,
                "score": review.score,
                "outdated": present != (review.definition_hash, review.package_hash),
                "created_at": review.created_at,
            }
    return result


# --------------------------------------------------------------------------- stopping and removing
async def _own(session: AsyncSession, actor: User, review_id: str) -> TaskReview:
    row = await get_review(session, review_id)
    if not may_change(row, actor):
        raise Forbidden("This review was requested by someone else.")
    return row


async def cancel(session: AsyncSession, actor: User, review_id: str) -> TaskReview:
    row = await _own(session, actor, review_id)
    # A worker may take the review up at this very moment, so each change names the state it starts from.
    waiting = update(TaskReview).where(TaskReview.id == row.id, TaskReview.status == "queued").values(status="cancelled", finished_at=utcnow())
    result: Any = await session.execute(waiting.execution_options(synchronize_session=False))
    if result.rowcount == 0:
        running = update(TaskReview).where(TaskReview.id == row.id, TaskReview.status == "running").values(control="cancel")
        await session.execute(running.execution_options(synchronize_session=False))
    await session.refresh(row)
    return row


async def remove(session: AsyncSession, actor: User, review_id: str) -> TaskReview:
    row = await _own(session, actor, review_id)
    if row.status in ACTIVE:
        raise Conflict("This review is still under way. Stop it first.")
    await session.delete(row)
    await session.flush()
    return row


__all__ = ["ACTIVE", "cancel", "conclude", "detail", "get_review", "last_reviews", "list_reviews", "remove", "request", "serialize"]
