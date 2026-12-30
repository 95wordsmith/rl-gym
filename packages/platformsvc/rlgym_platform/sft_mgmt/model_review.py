"""A model's opinion of a handed-in trajectory (D-109).

A person who may review a trajectory can ask a model to read it first. The model is shown what a model is
shown when it is trained on the trajectory - the instructions, the turns, the tool calls and what they
returned - together with the project's guidelines and rubric, and hands in a recommendation, a score per
rubric criterion, remarks on turns and a summary.

It is an opinion. It decides nothing, it changes no state of the trajectory and it is not part of an export:
approving, returning and rejecting stay with a person, and everything the model wrote is shown as written by
that model. The conversation is sent to the model's provider, which the page says before it is asked for.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timedelta
from typing import Any

from rlgym_core import Message, ModelResponse, SamplingParams, SftSettings, SftTurn, ToolSpec
from rlgym_providers import ModelError, TransientModelError
from rlgym_providers.factory import resolve_adapter
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import utcnow
from ..errors import Conflict, DomainError, Forbidden
from ..jobs import job
from ..model_mgmt.service import KEYLESS_PROVIDERS, default_context_window, to_model_config, usable_model
from ..models import ModelEntry, SftModelReview, SftProject, SftTrajectory, User
from ..review_mgmt.reviewer import budget
from ..run_mgmt.execute import run_slots
from ..security import redact_text
from . import origin, projects, review, trajectories

logger = logging.getLogger("rlgym.platform.sft.model_review")

TOOL_NAME = "submit_review"
RECOMMENDATIONS = ("approve", "return", "reject")
SEVERITIES = ("high", "medium", "low")
#: A review that is waiting for a worker or being written.
OPEN = ("queued", "running")
#: The states of a trajectory in which a review of it makes sense: it was handed in and is not decided.
REVIEWABLE = ("submitted", "in_review")
QUEUE_SECONDS = 1800.0
MIN_CALL_SECONDS = 120.0
GRACE_SECONDS = 90.0
MAX_FINDINGS = 40
MAX_TEXT = 4_000

NOTICE = (
    "Written by a model. It is an opinion and decides nothing: a person approves, returns or rejects. "
    "To write it, the conversation was sent to the model's provider."
)


class _Failed(Exception):
    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind


# --------------------------------------------------------------------------- what the model is asked
def instructions(rubric: list[dict[str, Any]]) -> str:
    criteria = "\n".join(
        f"- `{item['id']}` - {item.get('label') or item['id']} (0 to {item.get('max_score', 5)}){': ' + item['description'] if item.get('description') else ''}"
        for item in rubric
    )
    return (
        "You review a conversation that was written by a person as a training example for an assistant that works with tools. "
        "Judge the assistant's turns: whether it did what the user asked, used the right tools with the right arguments, "
        "relied only on what the conversation and the tool results show, and told the user the truth about what was done. "
        "The tool results are real: they were returned by the tools and nobody typed them.\n\n"
        f"Hand in your review by calling `{TOOL_NAME}` once, with:\n"
        "- `recommendation`: `approve` (good as a training example), `return` (worth fixing, say what) or `reject` (not usable);\n"
        "- `summary`: two to five sentences;\n"
        "- `scores`: one entry per criterion of the rubric, with a short reason;\n"
        "- `findings`: what is wrong or doubtful, each with the number of the turn it is about (as numbered in the conversation), "
        "a severity (`high`, `medium`, `low`) and one or two sentences. No findings is a valid answer.\n\n"
        + (f"The rubric:\n{criteria}\n\n" if criteria else "This project has no rubric: leave `scores` empty.\n\n")
        + "Write nothing besides the call."
    )


def tool_spec(rubric: list[dict[str, Any]]) -> ToolSpec:
    return ToolSpec(
        name=TOOL_NAME,
        description="Hand in the review of the conversation.",
        input_schema={
            "type": "object",
            "properties": {
                "recommendation": {"type": "string", "enum": list(RECOMMENDATIONS)},
                "summary": {"type": "string"},
                "scores": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "criterion": {"type": "string", "enum": [item["id"] for item in rubric]} if rubric else {"type": "string"},
                            "score": {"type": "integer"},
                            "reason": {"type": "string"},
                        },
                        "required": ["criterion", "score"],
                    },
                },
                "findings": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {"turn": {"type": ["integer", "null"]}, "severity": {"type": "string", "enum": list(SEVERITIES)}, "text": {"type": "string"}},
                        "required": ["severity", "text"],
                    },
                },
            },
            "required": ["recommendation", "summary", "scores", "findings"],
        },
    )


def _cut(text: str, most: int) -> str:
    return text if len(text) <= most else f"{text[:most]}\n[... {len(text) - most} more characters left out ...]"


def conversation(turns: list[SftTurn], *, thinking_mode: bool, room: int) -> str:
    """The turns as numbered text. A tool result belongs to the assistant turn before it and carries its number."""
    share = max(600, room // max(1, len(turns)))
    parts: list[str] = []
    number = 0
    for turn in turns:
        if turn.role == "tool":
            result = turn.result
            state = "ok" if result is not None and result.ok else f"error {result.error_code or ''}".strip() if result is not None else "not run"
            parts.append(f"[turn {number}] result of {turn.tool_name} ({state}):\n{_cut(result.content if result is not None else '', share)}")
            continue
        number += 1
        lines = [f"[turn {number}] {turn.role}:"]
        if thinking_mode and turn.role == "assistant" and turn.thinking:
            lines.append(f"(reasoning written for training) {_cut(turn.thinking, share)}")
        if turn.content:
            lines.append(_cut(turn.content, share))
        for call in turn.tool_calls:
            lines.append(f"calls {call.name} with {_cut(json.dumps(call.arguments, ensure_ascii=False), share)}")
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


def material(project: SftProject, row: SftTrajectory, turns: list[SftTurn], system_message: str, *, room: int) -> str:
    guidelines = (project.guidelines or "").strip()
    fixed = [
        ("The project's guidelines for authors", _cut(guidelines, room // 6) if guidelines else "(none)"),
        ("The instructions the assistant was given", _cut(system_message.strip(), room // 4) if system_message.strip() else "(none)"),
    ]
    used = sum(len(text) for _, text in fixed)
    fixed.append(("The conversation", conversation(turns, thinking_mode=row.thinking_mode, room=max(2_000, room - used))))
    return "\n\n".join(f"## {title}\n\n{text}" for title, text in fixed)


# --------------------------------------------------------------------------- the answer
def _candidate(response: ModelResponse) -> dict[str, Any]:
    for call in response.message.tool_calls:
        if call.parse_error:
            raise _Failed("unreadable", f"The model's review could not be read: {call.parse_error}")
        if call.arguments:
            return call.arguments
    text = response.message.content or ""
    for start in (match.start() for match in re.finditer(r"\{", text)):
        try:
            value, _ = json.JSONDecoder().raw_decode(text[start:])
        except ValueError:
            continue
        if isinstance(value, dict) and ("recommendation" in value or "summary" in value):
            return value
    raise _Failed("unreadable", "The model did not hand in a review in the form it was asked for.")


def read_answer(response: ModelResponse, rubric: list[dict[str, Any]], turn_count: int) -> dict[str, Any]:
    """The review as it is stored. What cannot be read is left out; a review without a recommendation is refused."""
    given = _candidate(response)
    recommendation = str(given.get("recommendation") or "").strip().lower()
    recommendation = {"approved": "approve", "returned": "return", "rejected": "reject", "revise": "return"}.get(recommendation, recommendation)
    if recommendation not in RECOMMENDATIONS:
        raise _Failed("unreadable", "The model's review names no recommendation (approve, return or reject).")
    limits = {item["id"]: int(item.get("max_score", 5)) for item in rubric}
    scores: list[dict[str, Any]] = []
    listed = given.get("scores")
    if isinstance(listed, dict):
        listed = [{"criterion": key, "score": value} for key, value in listed.items()]
    for entry in listed if isinstance(listed, list) else []:
        if not isinstance(entry, dict) or entry.get("criterion") not in limits or any(score["criterion"] == entry["criterion"] for score in scores):
            continue
        try:
            value = round(float(entry.get("score")))
        except (TypeError, ValueError):
            continue
        if 0 <= value <= limits[entry["criterion"]]:
            scores.append({"criterion": entry["criterion"], "score": value, "max_score": limits[entry["criterion"]], "reason": str(entry.get("reason") or "")[:MAX_TEXT]})
    findings: list[dict[str, Any]] = []
    for entry in given.get("findings") if isinstance(given.get("findings"), list) else []:
        text = str(entry.get("text") or "").strip() if isinstance(entry, dict) else ""
        if not text:
            continue
        turn = entry.get("turn")
        severity = str(entry.get("severity") or "").strip().lower()
        findings.append(
            {
                "turn": turn if isinstance(turn, int) and not isinstance(turn, bool) and 1 <= turn <= turn_count else None,
                "severity": severity if severity in SEVERITIES else "medium",
                "text": text[:MAX_TEXT],
            }
        )
    return {"recommendation": recommendation, "summary": str(given.get("summary") or "").strip()[:MAX_TEXT], "scores": scores, "findings": findings[:MAX_FINDINGS]}


# --------------------------------------------------------------------------- asking and reading
def _lost(row: SftModelReview, message: str, now: datetime) -> None:
    row.status, row.error, row.finished_at = "failed", {"kind": "worker_lost", "message": message}, now


def expire(row: SftModelReview, now: datetime | None = None) -> None:
    """A review whose worker died must not block the next one for ever."""
    now = now or utcnow()
    if row.status == "queued" and row.created_at < now - timedelta(seconds=QUEUE_SECONDS):
        _lost(row, "No worker picked this review up. Ask for it again.", now)
    elif row.status == "running":
        deadline = row.deadline_at or ((row.started_at or row.created_at) + timedelta(seconds=QUEUE_SECONDS))
        if deadline < now:
            _lost(row, "The worker that was writing this review stopped responding. Ask for it again.", now)


def serialize(row: SftModelReview, *, stale: bool = False, requested_by: str | None = None) -> dict[str, Any]:
    return {
        "id": row.id,
        "trajectory_id": row.trajectory_id,
        "version": row.version,
        "status": row.status,
        "model": {"id": row.model_id, "name": row.model_name, "label": row.model_label},
        "requested_by": requested_by,
        "recommendation": row.recommendation,
        "summary": row.summary,
        "scores": row.scores or [],
        "findings": row.findings or [],
        "error": row.error,
        "usage": row.usage or {},
        #: The conversation was changed after the model read it.
        "stale": stale,
        "notice": NOTICE,
        "created_at": row.created_at,
        "finished_at": row.finished_at,
    }


async def _reviews(session: AsyncSession, trajectory_id: str) -> list[SftModelReview]:
    rows = list((await session.scalars(select(SftModelReview).where(SftModelReview.trajectory_id == trajectory_id).order_by(SftModelReview.created_at.desc(), SftModelReview.id.desc()))).all())
    for row in rows:
        expire(row)
    return rows


def may_ask(project: SftProject, row: SftTrajectory, actor: User) -> dict[str, str] | None:
    """Why ``actor`` may not ask a model about this trajectory. ``None``: they may."""
    blocked = review.problem(project, row, actor)
    if blocked:
        return blocked
    if row.state not in REVIEWABLE:
        return {"code": "NOT_HANDED_IN", "message": "A model reviews a trajectory that was handed in and is not decided yet."}
    return None


async def list_for(session: AsyncSession, actor: User, trajectory_id: str) -> dict[str, Any]:
    row = await trajectories.readable(session, trajectory_id, actor)
    project = await projects.get_project(session, row.project_id)
    rows = await _reviews(session, row.id)
    names = await trajectories.user_names(session, {item.requested_by for item in rows})
    basis = origin.basis(trajectories.turns_of(row))
    blocked = may_ask(project, row, actor)
    return {
        "items": [serialize(item, stale=item.basis != basis, requested_by=names.get(item.requested_by or "")) for item in rows],
        "can_ask": blocked is None and not any(item.status in OPEN for item in rows),
        "blocked": blocked,
        "notice": NOTICE,
    }


async def models(session: AsyncSession) -> list[dict[str, Any]]:
    """The models a reviewer can ask: enabled ones that write themselves. Names only."""
    rows = (await session.scalars(select(ModelEntry).where(ModelEntry.enabled.is_(True)).order_by(ModelEntry.display_name))).all()
    return [{"id": row.id, "name": row.display_name, "label": f"{row.provider}/{row.model_identifier}"} for row in rows if not row.is_scripted]


async def request(session: AsyncSession, actor: User, trajectory_id: str, model_id: str) -> SftModelReview:
    """Ask a model for its opinion. The caller queues the job once this is stored."""
    row = await trajectories.readable(session, trajectory_id, actor)
    project = await projects.get_project(session, row.project_id)
    blocked = may_ask(project, row, actor)
    if blocked:
        raise Forbidden(blocked["message"], details={"code": blocked["code"]})
    entry = await usable_model(session, model_id)
    pending = next((item for item in await _reviews(session, row.id) if item.status in OPEN), None)
    if pending is not None:
        raise Conflict("A model is already reviewing this trajectory. Wait for it to finish.", details={"code": "MODEL_REVIEW_PENDING", "model_review_id": pending.id})
    made = SftModelReview(
        trajectory_id=row.id,
        project_id=project.id,
        version=row.version,
        basis=origin.basis(trajectories.turns_of(row)),
        requested_by=actor.id,
        model_id=entry.id,
        model_name=entry.display_name,
        model_label=f"{entry.provider}/{entry.model_identifier}",
        status="queued",
        summary="",
        scores=[],
        findings=[],
        usage={},
    )
    session.add(made)
    await session.flush()
    return made


async def could_not_queue(platform: PlatformContext, review_id: str) -> None:
    async with platform.session() as session:
        await session.execute(
            update(SftModelReview)
            .where(SftModelReview.id == review_id, SftModelReview.status == "queued")
            .values(status="failed", finished_at=utcnow(), error={"kind": "queue", "message": "The review could not be handed to a worker."})
        )


# --------------------------------------------------------------------------- the worker's side
@job("sft_model_review")
async def write_review(platform: PlatformContext, review_id: str) -> str | None:
    """Carry out a queued model review. Returns how it ended, or ``None`` when there was nothing to do."""
    async with run_slots(platform):
        return await _write(platform, review_id)


async def _store(platform: PlatformContext, review_id: str, **values: Any) -> None:
    async with platform.session() as session:
        await session.execute(update(SftModelReview).where(SftModelReview.id == review_id, SftModelReview.status == "running").values(**values))


def _error(kind: str, message: str) -> dict[str, Any]:
    return {"status": "failed", "error": {"kind": kind, "message": message}}


async def _write(platform: PlatformContext, review_id: str) -> str | None:
    async with platform.session() as session:
        claim = update(SftModelReview).where(SftModelReview.id == review_id, SftModelReview.status == "queued").values(status="running", started_at=utcnow())
        result: Any = await session.execute(claim)
        if result.rowcount == 0:
            return None  # delivered twice
    values: dict[str, Any] = {}
    try:
        values = await _review(platform, review_id)
    except _Failed as exc:
        values = _error(exc.kind, str(exc))
    except DomainError as exc:
        values = _error("setup_error", exc.message)
    except asyncio.CancelledError:
        values = _error("worker_interrupted", "The worker that was writing this review was stopped.")
        raise
    except Exception as exc:  # noqa: BLE001 - never leave a review stuck in "running"
        logger.exception("model review %s crashed", review_id)
        values = _error("internal_error", f"Unexpected error while the review was written: {type(exc).__name__}")
    finally:
        await asyncio.shield(_store(platform, review_id, **values, finished_at=utcnow()))
    logger.info("model review finished", extra={"model_review": review_id, "status": values["status"]})
    return str(values["status"])


async def _generate(adapter: Any, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> ModelResponse:
    try:
        return await adapter.generate(messages, tools, params)
    except TransientModelError:
        await asyncio.sleep(1.0)
        return await adapter.generate(messages, tools, params)


async def _review(platform: PlatformContext, review_id: str) -> dict[str, Any]:
    async with platform.session() as session:
        made = await session.get(SftModelReview, review_id)
        row = await session.get(SftTrajectory, made.trajectory_id) if made is not None else None
        if made is None or row is None:
            raise _Failed("setup_error", "The trajectory of this review no longer exists.")
        project = await projects.get_project(session, row.project_id)
        turns = trajectories.turns_of(row)
        if origin.basis(turns) != made.basis:
            raise _Failed("stale", "The conversation changed before the model began to read it. Ask for the review again.")
        entry = await usable_model(session, made.model_id or "")
        model = to_model_config(platform, entry)
        model.context_window = default_context_window(entry)
        rubric = list(project.rubric or [])
        room, output = budget(model.context_window, model.max_output_tokens)
        system_message = SftSettings.model_validate(row.settings).system_message or ""
        text = material(project, row, turns, system_message, room=room)
        turn_count = sum(1 for turn in turns if turn.role != "tool")
    if model.api_key is None and model.provider not in KEYLESS_PROVIDERS:
        raise _Failed("setup_error", f"No API key is stored for model {model.display_name!r}. Add one on the Models page.")
    secrets = (model.api_key,) if model.api_key else ()
    timeout = max(model.timeout_seconds, MIN_CALL_SECONDS)
    await _store(platform, review_id, deadline_at=utcnow() + timedelta(seconds=2 * timeout + GRACE_SECONDS))

    messages = [Message(role="system", content=instructions(rubric)), Message(role="user", content=text)]
    params = SamplingParams(temperature=model.temperature, max_output_tokens=output, timeout_seconds=timeout, extra=dict(model.extra_params))
    try:
        adapter = await resolve_adapter(model)
    except ModelError as exc:
        raise _Failed("model_error", f"The model cannot be used: {redact_text(str(exc), secrets)}") from exc
    try:
        response = await _generate(adapter, messages, [tool_spec(rubric)], params)
    except ModelError as exc:
        raise _Failed("model_error", f"Model provider error: {redact_text(str(exc), secrets)}") from exc
    finally:
        try:
            await adapter.aclose()
        except Exception:  # noqa: BLE001
            logger.warning("closing the model adapter failed", exc_info=True)

    answer = read_answer(response, rubric, turn_count)
    usage = response.usage
    return {
        "status": "completed",
        **answer,
        "usage": {
            "tokens_in": usage.tokens_in,
            "tokens_out": usage.tokens_out,
            "reported": usage.reported,
            "estimated_cost": round(model.pricing.cost(usage.tokens_in, usage.tokens_out), 8),
            "duration_ms": round(response.latency_ms, 1),
            "resolved_model": response.resolved_model,
            "material_chars": len(text),
        },
    }
