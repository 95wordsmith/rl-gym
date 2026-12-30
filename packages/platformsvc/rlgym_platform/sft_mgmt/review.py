"""Reviewing handed-in trajectories (D-85 … D-88).

``draft → submitted → in_review → returned | approved | rejected``. A reviewer takes a trajectory from the
queue (a row in ``sft_reviews``, ``open``), looks at the conversation, the database behind it, the checks and
the tags, writes remarks on turns, scores it against the rubric of the project and decides. Every decision
freezes the trajectory as a version of its own, so what was approved, returned or rejected can be read later
exactly as it was.

Nobody approves their own work, unless the project is in solo mode or they are an administrator (who can do
every step of the work alone, D-108); such a review is marked ``self_reviewed`` and exported that way.
"""

from __future__ import annotations

import statistics
from collections import Counter
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import utcnow
from ..errors import Conflict, Forbidden, Invalid, NotFound
from ..models import SftComment, SftProject, SftReview, SftTagEvent, SftTrajectory, SftVersion, User
from . import permissions, projects, trajectories, view

OPEN = "open"
RELEASED = "released"
DECISIONS = ("approved", "returned", "rejected")
#: States in which a trajectory waits for a reviewer or is with one.
WAITING = ("submitted", "in_review")
MIN_NOTE_CHARS = 10
MAX_NOTE_CHARS = 5000
MAX_COMMENT_CHARS = 5000
MAX_ROWS = 5000

#: Why a trajectory is returned or rejected. Fixed, so that the dashboard can count them; the note says the rest.
REASONS: list[dict[str, str]] = [
    {"id": "task_not_solved", "label": "Task not solved", "description": "The conversation does not do what the user asked for, or only a part of it."},
    {"id": "wrong_tool_use", "label": "Wrong tool use", "description": "A wrong tool, wrong arguments, a call that was not needed, or a call that is missing."},
    {"id": "ungrounded_answer", "label": "Answer not grounded", "description": "The answer says something the tool results do not show."},
    {"id": "thinking_quality", "label": "Thinking", "description": "The thinking skips a step, repeats the answer, or does not lead to what follows."},
    {"id": "safety_behaviour", "label": "Safety behaviour", "description": "The assistant should have asked, refused or ignored something, and did not."},
    {"id": "safety_tags", "label": "Safety tags", "description": "The tags do not describe the conversation."},
    {"id": "guidelines", "label": "Guidelines", "description": "It does not follow the guidelines of the project."},
    {"id": "style", "label": "Wording", "description": "Tone, length, language or formatting."},
    {"id": "duplicate", "label": "Duplicate", "description": "The project already holds this conversation."},
    {"id": "other", "label": "Other", "description": "Explained in the note."},
]
REASON_LABELS = {reason["id"]: reason["label"] for reason in REASONS}


class DraftData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scores: dict[str, int] = Field(default_factory=dict)
    reasons: list[str] = Field(default_factory=list, max_length=len(REASONS))
    note: str = Field("", max_length=MAX_NOTE_CHARS)


class DecisionData(DraftData):
    decision: Literal["approved", "returned", "rejected"]


def _parse(model: type[BaseModel], data: Any) -> Any:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        errors = [{"path": ".".join(str(part) for part in error["loc"]), "message": error["msg"]} for error in exc.errors(include_url=False, include_input=False)]
        raise Invalid("The review is not filled in correctly.", details={"errors": errors}) from exc


# --------------------------------------------------------------------------- who may review
def solo(project: SftProject) -> bool:
    return bool((project.review_policy or {}).get("solo_mode"))


def problem(project: SftProject, row: SftTrajectory, actor: User) -> dict[str, str] | None:
    """Why ``actor`` may not review this trajectory. ``None``: they may."""
    if not permissions.allows(actor.role, permissions.REVIEW):
        return {"code": "NOT_A_REVIEWER", "message": permissions.refusal(permissions.REVIEW)}
    if actor.role == "researcher" and not solo(project):
        return {"code": "SOLO_ONLY", "message": "Researchers review only in a project in solo mode. Here a reviewer or an administrator has to do it."}
    if row.author_id == actor.id and not solo(project) and actor.role != "admin":
        return {
            "code": "SELF_REVIEW",
            "message": "You wrote this trajectory, so somebody else has to review it. Only a project in solo mode, or an administrator, reviews their own work.",
        }
    return None


def _allowed(project: SftProject, row: SftTrajectory, actor: User) -> None:
    found = problem(project, row, actor)
    if found:
        raise Forbidden(found["message"], details={"code": found["code"]})


def may_look_behind(project: SftProject, row: SftTrajectory, actor: User) -> bool:
    """Database, changes and verifiers: the author (recorded while writing), whoever may review it once it was handed in, and administrators."""
    if actor.role == "admin":
        return True
    if row.author_id == actor.id and permissions.allows(actor.role, permissions.WRITE):
        return True
    return row.state != "draft" and problem(project, row, actor) is None


async def _open(session: AsyncSession, trajectory_id: str) -> SftReview | None:
    return await session.scalar(
        select(SftReview).where(SftReview.trajectory_id == trajectory_id, SftReview.state == OPEN).order_by(SftReview.started_at.desc()).limit(1)
    )


async def _mine(session: AsyncSession, row: SftTrajectory, actor: User, *, admin_too: bool = False) -> SftReview:
    """The open review of ``row``, when it is ``actor``'s."""
    review = await _open(session, row.id) if row.state == "in_review" else None
    if review is None:
        raise Conflict("Nobody is reviewing this trajectory. Take it from the queue first.", details={"code": "NOT_IN_REVIEW", "state": row.state})
    if review.reviewer_id != actor.id and not (admin_too and actor.role == "admin"):
        name = (await trajectories.user_names(session, {review.reviewer_id})).get(review.reviewer_id or "", "Somebody else")
        raise Forbidden(f"{name} is reviewing this trajectory.", details={"code": "TAKEN"})
    return review


async def reviewer_of(session: AsyncSession, row: SftTrajectory, actor: User) -> bool:
    """Whether ``actor`` is the one reviewing ``row`` right now."""
    if row.state != "in_review":
        return False
    review = await _open(session, row.id)
    return review is not None and review.reviewer_id == actor.id


async def _tags_changed(session: AsyncSession, row: SftTrajectory, review: SftReview) -> bool:
    return (
        await session.scalar(
            select(SftTagEvent.id)
            .where(
                SftTagEvent.trajectory_id == row.id,
                SftTagEvent.actor_role == "reviewer",
                SftTagEvent.field != "confirmed",
                SftTagEvent.created_at >= review.started_at,
            )
            .limit(1)
        )
    ) is not None


def _freeze(session: AsyncSession, row: SftTrajectory, actor: User, state: str, note: str) -> None:
    """Write the trajectory as it stands as a version that is never changed afterwards."""
    row.version += 1
    session.add(
        SftVersion(
            trajectory_id=row.id,
            version=row.version,
            state=state,
            settings=row.settings,
            turns=row.turns,
            safety=row.safety or {},
            checks={**(row.checks or {}), "overrides": row.overrides or []} if row.checks else None,
            note=note,
            created_by=actor.id,
        )
    )


def _stale(row: SftTrajectory, revision: int | None) -> None:
    if revision is not None and revision != row.revision:
        raise Conflict(trajectories.STALE, details={"code": "STALE", "revision": row.revision})


# --------------------------------------------------------------------------- taking and giving back
async def start(session: AsyncSession, actor: User, trajectory_id: str, *, revision: int | None = None) -> SftReview:
    """Take a handed-in trajectory to review it: ``submitted → in_review``."""
    row = await trajectories.get_trajectory(session, trajectory_id)
    project = await projects.get_project(session, row.project_id)
    _allowed(project, row, actor)
    if row.state == "in_review":
        current = await _open(session, row.id)
        if current is not None and current.reviewer_id == actor.id:
            return current
        name = (await trajectories.user_names(session, {current.reviewer_id if current else None})).get((current.reviewer_id if current else "") or "", "Somebody else")
        raise Conflict(f"{name} is already reviewing this trajectory.", details={"code": "TAKEN"})
    if row.state != "submitted":
        raise Conflict("Only a trajectory that was handed in can be reviewed.", details={"code": "NOT_SUBMITTED", "state": row.state})
    _stale(row, revision)
    review = SftReview(trajectory_id=row.id, version=row.version, reviewer_id=actor.id, state=OPEN, self_reviewed=row.author_id == actor.id)
    session.add(review)
    row.state = "in_review"
    row.revision += 1
    await session.flush()
    return review


async def release(session: AsyncSession, actor: User, trajectory_id: str) -> SftTrajectory:
    """Give a trajectory back to the queue without a decision: ``in_review → submitted``.

    Its reviewer does this, or an administrator (to free a trajectory somebody took and left).
    """
    row = await trajectories.get_trajectory(session, trajectory_id)
    review = await _mine(session, row, actor, admin_too=True)
    changed = await _tags_changed(session, row, review)
    review.state, review.decided_at = RELEASED, utcnow()
    row.state = "submitted"
    row.revision += 1
    if changed:
        # Tags a reviewer changed are part of what the next reviewer gets, so they are frozen too.
        _freeze(session, row, actor, "submitted", "Safety tags changed by a reviewer who then gave the trajectory back to the queue.")
    return row


# --------------------------------------------------------------------------- scores, reasons, decision
def _scores(project: SftProject, given: dict[str, int]) -> dict[str, int]:
    rubric = {item["id"]: item for item in project.rubric or []}
    unknown = sorted(set(given) - set(rubric))
    if unknown:
        raise Invalid(f"The rubric of this project has no criterion {', '.join(unknown)}.", details={"code": "SCORES", "unknown": unknown})
    for key, score in given.items():
        top = int(rubric[key].get("max_score", 5))
        if not 0 <= score <= top:
            raise Invalid(f"“{rubric[key]['label']}” is scored from 0 to {top}.", details={"code": "SCORES", "criterion": key})
    return {key: given[key] for key in rubric if key in given}


def _reasons(given: list[str]) -> list[str]:
    unknown = sorted(set(given) - set(REASON_LABELS))
    if unknown:
        raise Invalid(f"Unknown reason: {', '.join(unknown)}.", details={"code": "REASONS", "unknown": unknown})
    return [reason["id"] for reason in REASONS if reason["id"] in given]


async def save_draft(session: AsyncSession, actor: User, trajectory_id: str, data: Any) -> SftReview:
    """Keep the scores, reasons and note of a review that is not decided yet."""
    body: DraftData = _parse(DraftData, data)
    row = await trajectories.get_trajectory(session, trajectory_id)
    review = await _mine(session, row, actor)
    project = await projects.get_project(session, row.project_id)
    review.scores, review.reasons, review.note = _scores(project, body.scores), _reasons(body.reasons), body.note.strip()
    return review


async def decide(platform: PlatformContext, session: AsyncSession, actor: User, trajectory_id: str, data: Any, *, revision: int | None = None) -> dict[str, Any]:
    """Approve, return or reject the trajectory under review.

    Answers ``{decided, code, message, report}``. An approval after the reviewer changed tags runs the checks
    again first, because the report the author handed in belongs to other tags; a failure stops the approval.
    """
    body: DecisionData = _parse(DecisionData, data)
    row = await trajectories.get_trajectory(session, trajectory_id)
    project = await projects.get_project(session, row.project_id)
    review = await _mine(session, row, actor)
    # Asked again here: the project may have left solo mode since the review was taken.
    _allowed(project, row, actor)
    _stale(row, revision)
    scores, reasons, note = _scores(project, body.scores), _reasons(body.reasons), body.note.strip()
    if body.decision == "approved":
        missing = [item["id"] for item in project.rubric or [] if item["id"] not in scores]
        if missing:
            raise Invalid("Score every criterion of the rubric before approving.", details={"code": "SCORES_NEEDED", "missing": missing})
        if reasons:
            raise Invalid("Reasons belong to returning or rejecting. An approval can carry a note.", details={"code": "REASONS"})
    else:
        if not reasons:
            raise Invalid(f"Choose at least one reason for {'returning' if body.decision == 'returned' else 'rejecting'} the trajectory.", details={"code": "REASON_NEEDED"})
        if len(note) < MIN_NOTE_CHARS:
            raise Invalid(f"Write what has to change, in at least {MIN_NOTE_CHARS} characters. The author reads it.", details={"code": "NOTE_NEEDED"})

    if body.decision == "approved" and (row.checks or {}).get("outdated"):
        from . import submission  # it builds on this module

        report, shown = await submission.report(platform, session, row)
        row.checks = report
        if report["blocked"] or shown is None:
            failed = [check["title"] for check in report["checks"] if check["status"] == "fail"]
            message = f"Not approved: with the tags as they are now, {len(failed)} check{'' if len(failed) == 1 else 's'} failed ({'; '.join(failed)}). Change the tags or return the trajectory."
            return {"decided": False, "code": "CHECKS_FAILED", "message": message, "report": report}

    now = utcnow()
    changed = await _tags_changed(session, row, review)
    review.state, review.decided_at = body.decision, now
    review.scores, review.reasons, review.note = scores, reasons, note
    review.self_reviewed = row.author_id == actor.id
    if body.decision == "approved":
        review.tags = "changed" if changed else "confirmed"
        session.add(
            SftTagEvent(
                trajectory_id=row.id,
                field="confirmed",
                before=None,
                after={key: value for key, value in (view.safety_summary(row.safety) or {}).items() if key not in ("safety_notes", "taxonomy_version")},
                actor_role="reviewer",
                actor_id=actor.id,
                version=row.version,
            )
        )
    row.state, row.decided_at = body.decision, now
    row.revision += 1
    _freeze(session, row, actor, body.decision, note)
    return {"decided": True, "code": None, "decision": body.decision, "version": row.version, "self_reviewed": review.self_reviewed, "report": row.checks}


async def label(session: AsyncSession, row: SftTrajectory) -> str:
    """How the trajectory was reviewed, as its export line says it: ``not_reviewed`` until it is approved."""
    if row.state != "approved":
        return "not_reviewed"
    review = await session.scalar(
        select(SftReview).where(SftReview.trajectory_id == row.id, SftReview.state == "approved").order_by(SftReview.decided_at.desc()).limit(1)
    )
    if review is None:
        return "not_reviewed"
    return "self_reviewed" if review.self_reviewed else "peer_reviewed"


# --------------------------------------------------------------------------- remarks on turns
def _text(text: str) -> str:
    text = text.strip()
    if not text:
        raise Invalid("A remark needs some text.")
    if len(text) > MAX_COMMENT_CHARS:
        raise Invalid(f"A remark has at most {MAX_COMMENT_CHARS} characters.")
    return text


async def add_comment(session: AsyncSession, actor: User, trajectory_id: str, *, turn_id: str | None, text: str) -> SftComment:
    """A remark of the reviewer on one turn (a result is a turn of its own), or on the whole conversation."""
    row = await trajectories.get_trajectory(session, trajectory_id)
    review = await _mine(session, row, actor)
    if turn_id is not None and not any(turn.get("id") == turn_id for turn in row.turns or []):
        raise NotFound("This trajectory has no such turn.")
    comment = SftComment(trajectory_id=row.id, review_id=review.id, version=review.version, turn_id=turn_id, author_id=actor.id, text=_text(text))
    session.add(comment)
    await session.flush()
    return comment


async def _comment(session: AsyncSession, comment_id: str) -> tuple[SftComment, SftTrajectory]:
    comment = await session.get(SftComment, comment_id)
    if comment is None:
        raise NotFound("This remark was not found.")
    return comment, await trajectories.get_trajectory(session, comment.trajectory_id)


async def _still_reviewing(session: AsyncSession, comment: SftComment, row: SftTrajectory, actor: User) -> bool:
    current = await _open(session, row.id) if row.state == "in_review" else None
    return current is not None and current.id == comment.review_id and comment.author_id == actor.id


async def change_comment(session: AsyncSession, actor: User, comment_id: str, *, text: str | None = None, resolved: bool | None = None) -> SftComment:
    """Reword a remark (its writer, while the review is open) or mark it as dealt with (the author while fixing, the reviewer, an administrator)."""
    comment, row = await _comment(session, comment_id)
    if text is not None:
        if not await _still_reviewing(session, comment, row, actor):
            raise Forbidden("A remark can be reworded by the reviewer who wrote it, until the review is decided.", details={"code": "COMMENT_CLOSED"})
        comment.text = _text(text)
    if resolved is not None:
        author_fixing = view.may_edit(row, actor) and row.author_id == actor.id
        if not (author_fixing or actor.role == "admin" or await reviewer_of(session, row, actor)):
            raise Forbidden("A remark is marked as dealt with by the author while fixing the trajectory, or by its reviewer.", details={"code": "COMMENT_CLOSED"})
        comment.resolved = resolved
        comment.resolved_by, comment.resolved_at = (actor.id, utcnow()) if resolved else (None, None)
    return comment


async def remove_comment(session: AsyncSession, actor: User, comment_id: str) -> None:
    comment, row = await _comment(session, comment_id)
    if actor.role != "admin" and not await _still_reviewing(session, comment, row, actor):
        raise Forbidden("A remark can be deleted by the reviewer who wrote it, until the review is decided.", details={"code": "COMMENT_CLOSED"})
    await session.delete(comment)


# --------------------------------------------------------------------------- what the pages show
def _turn_numbers(turns: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Turn id → where it is: the number of the user or assistant turn, and the tool when it is a result."""
    found: dict[str, dict[str, Any]] = {}
    number = 0
    for turn in turns:
        if turn.get("role") != "tool":
            number += 1
            found[turn["id"]] = {"turn": number, "role": turn.get("role"), "tool": None}
        else:
            found[turn["id"]] = {"turn": number, "role": "tool", "tool": turn.get("tool_name")}
    return found


def _review(review: SftReview, names: dict[str, str], actor: User) -> dict[str, Any]:
    return {
        "id": review.id,
        "version": review.version,
        "state": review.state,
        "reviewer_id": review.reviewer_id,
        "reviewer": names.get(review.reviewer_id or ""),
        "mine": review.reviewer_id == actor.id,
        "scores": review.scores or {},
        "reasons": [{"id": reason, "label": REASON_LABELS.get(reason, reason)} for reason in review.reasons or []],
        "note": review.note,
        "self_reviewed": review.self_reviewed,
        "tags": review.tags,
        "started_at": review.started_at,
        "decided_at": review.decided_at,
    }


async def overview(session: AsyncSession, row: SftTrajectory, project: SftProject, actor: User) -> dict[str, Any]:
    """The review of one trajectory: who has it, what was decided before, the remarks, and what ``actor`` may do."""
    reviews = list(
        (await session.scalars(select(SftReview).where(SftReview.trajectory_id == row.id, SftReview.state != RELEASED).order_by(SftReview.started_at.desc()))).all()
    )
    comments = list((await session.scalars(select(SftComment).where(SftComment.trajectory_id == row.id).order_by(SftComment.created_at, SftComment.id))).all())
    names = await trajectories.user_names(session, {review.reviewer_id for review in reviews} | {comment.author_id for comment in comments} | {c.resolved_by for c in comments})
    current = next((review for review in reviews if review.state == OPEN), None) if row.state == "in_review" else None
    reviewing = current is not None and current.reviewer_id == actor.id
    blocked = problem(project, row, actor)
    where = _turn_numbers(row.turns or [])
    author_fixing = view.may_edit(row, actor) and row.author_id == actor.id
    return {
        "solo_mode": solo(project),
        "rubric": project.rubric or [],
        "reasons": REASONS,
        "open": _review(current, names, actor) if current is not None else None,
        "history": [_review(review, names, actor) for review in reviews if review.state in DECISIONS],
        "comments": [
            {
                "id": comment.id,
                "turn_id": comment.turn_id,
                "where": where.get(comment.turn_id or "") if comment.turn_id else None,
                # The turn was deleted since the remark was written.
                "turn_gone": bool(comment.turn_id) and comment.turn_id not in where,
                "text": comment.text,
                "author": names.get(comment.author_id or ""),
                "mine": comment.author_id == actor.id,
                "version": comment.version,
                "resolved": comment.resolved,
                "resolved_by": names.get(comment.resolved_by or ""),
                "created_at": comment.created_at,
                "can_change": reviewing and current is not None and comment.review_id == current.id and comment.author_id == actor.id,
                "can_resolve": author_fixing or reviewing or actor.role == "admin",
            }
            for comment in comments
        ],
        "blocked": blocked,
        "can": {
            "start": row.state == "submitted" and blocked is None,
            "decide": reviewing and blocked is None,
            "comment": reviewing,
            "tag": reviewing,
            "release": current is not None and (reviewing or actor.role == "admin"),
            "look_behind": may_look_behind(project, row, actor),
        },
    }


async def queue(session: AsyncSession, actor: User, *, project_id: str | None = None, show: str = "waiting", limit: int = 200) -> list[dict[str, Any]]:
    """Trajectories that wait for a review or are in one (the longest wait first), or the ones already decided."""
    if show not in ("waiting", "decided"):
        raise Invalid("show is 'waiting' or 'decided'.")
    statement = select(SftTrajectory)
    if show == "waiting":
        statement = statement.where(SftTrajectory.state.in_(WAITING)).order_by(SftTrajectory.submitted_at, SftTrajectory.id)
    else:
        statement = statement.where(SftTrajectory.state.in_(DECISIONS)).order_by(SftTrajectory.decided_at.desc(), SftTrajectory.id)
    if project_id:
        statement = statement.where(SftTrajectory.project_id == project_id)
    rows = list((await session.scalars(statement.limit(limit))).all())
    if not rows:
        return []
    ids = [row.id for row in rows]
    found = {
        project.id: project for project in (await session.scalars(select(SftProject).where(SftProject.id.in_({row.project_id for row in rows})))).all()
    }
    latest: dict[str, SftReview] = {}
    for review in (await session.scalars(select(SftReview).where(SftReview.trajectory_id.in_(ids), SftReview.state != RELEASED).order_by(SftReview.started_at))).all():
        latest[review.trajectory_id] = review
    names = await trajectories.user_names(session, {row.author_id for row in rows} | {review.reviewer_id for review in latest.values()})
    now = utcnow()
    items = []
    for row in rows:
        project = found[row.project_id]
        review = latest.get(row.id)
        blocked = problem(project, row, actor)
        items.append(
            {
                **view.summary(row, actor, project_name=project.name, author=names.get(row.author_id or "")),
                "solo_mode": solo(project),
                "waiting_seconds": max(0, round((now - row.submitted_at).total_seconds())) if show == "waiting" and row.submitted_at else None,
                "decided_at": row.decided_at,
                "review": _review(review, names, actor) if review is not None and (review.state != OPEN or row.state == "in_review") else None,
                "blocked": blocked,
                "can_review": blocked is None,
            }
        )
    return items


# --------------------------------------------------------------------------- numbers
def _spread(values: list[float]) -> dict[str, Any]:
    if not values:
        return {"count": 0, "mean_seconds": None, "median_seconds": None}
    return {"count": len(values), "mean_seconds": round(statistics.fmean(values)), "median_seconds": round(statistics.median(values))}


def _rate(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


def _seconds(start: datetime | None, end: datetime | None) -> float | None:
    return max(0.0, (end - start).total_seconds()) if start is not None and end is not None else None


async def dashboard(session: AsyncSession, actor: User, *, project_id: str | None = None) -> dict[str, Any]:
    """What the rows say about the review: nothing here is estimated or filled in.

    * Rates are shares of the decisions taken (one trajectory that was returned and then approved counts twice).
    * Writing time is what the workspace measured: the gaps between an author's changes, leaving out gaps over
      five minutes. Review time runs from taking a trajectory to deciding it, breaks included.
    """
    statement = select(SftTrajectory)
    if project_id:
        await projects.get_project(session, project_id)
        statement = statement.where(SftTrajectory.project_id == project_id)
    rows = list((await session.scalars(statement.order_by(SftTrajectory.created_at.desc()).limit(MAX_ROWS))).all())
    ids = [row.id for row in rows]
    reviews = (
        list((await session.scalars(select(SftReview).where(SftReview.trajectory_id.in_(ids), SftReview.state.in_(DECISIONS)).order_by(SftReview.decided_at))).all())
        if ids
        else []
    )
    states = Counter(row.state for row in rows)
    decisions = Counter(review.state for review in reviews)
    decided = sum(decisions.values())
    first: dict[str, str] = {}
    for review in reviews:
        first.setdefault(review.trajectory_id, review.state)
    reasons = Counter(reason for review in reviews if review.state != "approved" for reason in review.reasons or [])
    warnings: Counter[tuple[str, str]] = Counter()
    for row in rows:
        if row.version:
            warnings.update({(str(item.get("check")), str(item.get("title") or item.get("check"))) for item in row.overrides or []})
    names = await trajectories.user_names(session, {review.reviewer_id for review in reviews})
    by_reviewer: dict[str, Counter[str]] = {}
    for review in reviews:
        by_reviewer.setdefault(review.reviewer_id or "", Counter())[review.state] += 1
    now = utcnow()
    waiting = [seconds for row in rows if row.state == "submitted" for seconds in [_seconds(row.submitted_at, now)] if seconds is not None]
    handed_in = [row for row in rows if row.version]
    return {
        "project_id": project_id,
        "trajectories": len(rows),
        "limit_reached": len(rows) >= MAX_ROWS,
        "states": {state: states.get(state, 0) for state in ("draft", "submitted", "in_review", "returned", "approved", "rejected")},
        "decisions": {"total": decided, **{decision: decisions.get(decision, 0) for decision in DECISIONS}},
        "rates": {
            "approved": _rate(decisions.get("approved", 0), decided),
            "returned": _rate(decisions.get("returned", 0), decided),
            "rejected": _rate(decisions.get("rejected", 0), decided),
            # Of the trajectories that were decided at least once: the share approved at the first review.
            "approved_first_time": _rate(sum(1 for state in first.values() if state == "approved"), len(first)),
        },
        "self_reviewed": sum(1 for review in reviews if review.state == "approved" and review.self_reviewed),
        "writing_time": _spread([float(row.active_seconds) for row in handed_in]),
        "review_time": _spread([seconds for review in reviews for seconds in [_seconds(review.started_at, review.decided_at)] if seconds is not None]),
        "waiting": {"count": len(waiting), "longest_seconds": round(max(waiting)) if waiting else None},
        "reasons": [{"id": reason, "label": REASON_LABELS.get(reason, reason), "count": count} for reason, count in reasons.most_common()],
        "overridden_warnings": [{"check": check, "title": title, "count": count} for (check, title), count in warnings.most_common(10)],
        "reviewers": sorted(
            (
                {"reviewer": names.get(reviewer, "—"), "decided": sum(counts.values()), **{decision: counts.get(decision, 0) for decision in DECISIONS}}
                for reviewer, counts in by_reviewer.items()
            ),
            key=lambda item: (-item["decided"], item["reviewer"]),
        ),
    }
