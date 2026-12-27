"""Model-assisted drafting (D-93, D-94, D-95): a model proposes the next assistant turn; the author decides.

Off unless a project switches it on and names a model. A draft is one model call that carries what an agent
would be sent - the instructions, the tools and the conversation so far - and nothing of the hidden state.
It comes back as a proposal: it is not part of the conversation and none of its tool calls has run. When the
author accepts it, with or without changes, it becomes a turn like any other: the platform runs its calls and
writes down what they returned. The original draft, what became of it and the final text are kept, and the
turn says who wrote what (``origin.py``).

In a project with thinking mode the model is asked to write the reasoning as part of its answer, between
tags. That is text written for training, like the thinking a person writes. A reasoning summary a provider
returns on the side is not read, stored or shown here.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any

from rlgym_agent import conversation_system_message
from rlgym_core import Message, SamplingParams, SftSettings, SftTurn, ToolCall, ToolSpec
from rlgym_envruntime import Environment, EpisodeConfigError, GymPackageError, UntrustedPackageError
from rlgym_providers import ModelAdapter, ModelError, TransientModelError
from rlgym_providers.factory import fit_to_tools, resolve_adapter
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import utcnow
from ..errors import Conflict, DomainError, Forbidden, Invalid, NotFound
from ..jobs import job
from ..model_mgmt.service import KEYLESS_PROVIDERS, default_context_window, to_model_config, usable_model
from ..models import ModelEntry, SftDraft, SftProject, SftTrajectory, User
from ..run_mgmt.execute import run_slots
from ..security import redact_text
from . import export, origin, projects, trajectories, view

logger = logging.getLogger("rlgym.platform.sft.drafting")

#: A draft the author has not decided about, or that is still being written.
OPEN = ("queued", "running", "ready")
#: A draft that became a turn.
TAKEN = ("accepted", "edited")
#: A draft no worker picked up within this time is lost.
QUEUE_SECONDS = 1800.0
MIN_CALL_SECONDS = 120.0
GRACE_SECONDS = 90.0
MAX_DRAFT_CALLS = 20
MAX_DRAFT_CHARS = 200_000

TERMS_NOTICE = "This text was written by a model. Check the terms of the model's provider before you train another model on it."
#: Added to the instructions in thinking mode only, and kept with the draft: it is the one thing an agent would not be sent.
THINKING_NOTE = (
    "\n\n## How to write this turn\n"
    "Write the reasoning that leads to your next step between <thinking> and </thinking>, before anything else. "
    "Use only what is known at this point of the conversation. After the closing tag, say something to the user, "
    "call tools, or both. What you say must make sense without the reasoning."
)


class _Failed(Exception):
    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind


# --------------------------------------------------------------------------- what the model is sent
def messages_of(turns: list[SftTurn], *, thinking_mode: bool) -> list[Message]:
    """The conversation as a model call carries it: the same texts and results as a line of an export."""
    ids = export.call_ids(turns)
    messages: list[Message] = []
    for turn in turns:
        if turn.role == "user":
            messages.append(Message(role="user", content=turn.content))
        elif turn.role == "assistant":
            content = origin.with_thinking(turn.thinking, turn.content) if thinking_mode else turn.content
            calls = [ToolCall(id=ids[call.id], name=call.name, arguments=call.arguments) for call in turn.tool_calls]
            messages.append(Message(role="assistant", content=content or None, tool_calls=calls))
        else:
            call_id = ids.get(turn.tool_call_id or "", turn.tool_call_id)
            messages.append(Message(role="tool", tool_call_id=call_id, name=turn.tool_name, content=turn.result.content if turn.result is not None else ""))
    return messages


def read_reply(reply: Message, *, thinking_mode: bool) -> tuple[dict[str, Any], int]:
    """A model's answer as a draft: ``({content, thinking?, tool_calls}, calls that could not be read)``."""
    text = origin.without_reasoning(reply.content or "")
    thinking, content = origin.split_thinking(text) if thinking_mode else ("", text.strip())
    readable = [call for call in reply.tool_calls if not call.parse_error and call.name.strip()]
    draft: dict[str, Any] = {
        "content": content[:MAX_DRAFT_CHARS],
        "tool_calls": [{"name": call.name.strip(), "arguments": call.arguments} for call in readable[:MAX_DRAFT_CALLS]],
    }
    if thinking_mode:
        draft["thinking"] = thinking[:MAX_DRAFT_CHARS]
    return draft, len(reply.tool_calls) - len(draft["tool_calls"])


def is_empty(draft: dict[str, Any]) -> bool:
    return not (draft.get("content") or "").strip() and not draft.get("tool_calls") and not (draft.get("thinking") or "").strip()


# --------------------------------------------------------------------------- reading
async def get_draft(session: AsyncSession, draft_id: str) -> SftDraft:
    row = await session.get(SftDraft, draft_id)
    if row is None:
        raise NotFound(f"Draft {draft_id!r} was not found.")
    return row


def _lost(draft: SftDraft, message: str, now: datetime) -> None:
    draft.status, draft.error, draft.finished_at = "failed", {"kind": "worker_lost", "message": message}, now


def expire(draft: SftDraft, now: datetime | None = None) -> None:
    """A draft whose worker died must not block the next one for ever."""
    now = now or utcnow()
    if draft.status == "queued" and draft.created_at < now - timedelta(seconds=QUEUE_SECONDS):
        _lost(draft, "No worker picked this draft up. Ask for it again.", now)
    elif draft.status == "running":
        deadline = draft.deadline_at or ((draft.started_at or draft.created_at) + timedelta(seconds=QUEUE_SECONDS))
        if deadline < now:
            _lost(draft, "The worker that was writing this draft stopped responding. Ask for it again.", now)


def serialize(draft: SftDraft, *, stale: bool = False, requested_by: str | None = None) -> dict[str, Any]:
    return {
        "id": draft.id,
        "trajectory_id": draft.trajectory_id,
        "status": draft.status,
        "model_name": draft.model_name,
        "model_label": draft.model_label,
        "thinking_mode": draft.thinking_mode,
        #: What the model wrote, unchanged.
        "original": draft.original,
        #: The turn the author made of it, as it stands now.
        "final": draft.final,
        #: ``{reply, thinking}``: who wrote what in that turn.
        "origin": draft.origin,
        "turn_id": draft.turn_id,
        "reason": draft.reason,
        "error": draft.error,
        "usage": draft.usage or {},
        #: The conversation changed since the draft was asked for: it answers something that is no longer there.
        "stale": stale,
        "requested_by": requested_by,
        "created_at": draft.created_at,
        "started_at": draft.started_at,
        "finished_at": draft.finished_at,
        "resolved_at": draft.resolved_at,
    }


async def _drafts(session: AsyncSession, trajectory_id: str) -> list[SftDraft]:
    rows = list((await session.scalars(select(SftDraft).where(SftDraft.trajectory_id == trajectory_id).order_by(SftDraft.created_at.asc(), SftDraft.id.asc()).limit(500))).all())
    for row in rows:
        expire(row)
    return rows


def _can_be_answered(turns: list[SftTurn]) -> bool:
    """The next turn is the assistant's when a user turn or a tool result is the last thing that happened."""
    return bool(turns) and turns[-1].role != "assistant"


async def overview(session: AsyncSession, row: SftTrajectory, project: SftProject, actor: User) -> dict[str, Any]:
    """What the page of a trajectory needs to know about drafting: is it on, what is open, which turns began as a draft."""
    setting = projects.drafting_of(project, await projects.drafting_model(session, project))
    drafts = await _drafts(session, row.id)
    open_draft = next((draft for draft in reversed(drafts) if draft.status in OPEN), None)
    turns = trajectories.turns_of(row) if (setting["usable"] or open_draft is not None) else []
    return {
        "enabled": setting["enabled"],
        "model_name": setting["model_name"],
        "usable": setting["usable"],
        "can_request": setting["usable"] and view.may_edit(row, actor) and open_draft is None and _can_be_answered(turns),
        "notice": TERMS_NOTICE,
        "open": serialize(open_draft, stale=open_draft.basis != origin.basis(turns)) if open_draft is not None else None,
        #: turn id → the draft it began as.
        "turns": {draft.turn_id: {"draft_id": draft.id, "model_name": draft.model_name, "status": draft.status} for draft in drafts if draft.turn_id},
        "count": len(drafts),
    }


async def list_for(session: AsyncSession, actor: User, trajectory_id: str) -> list[dict[str, Any]]:
    """Every draft of a trajectory, the latest first: what the model wrote beside what the author made of it."""
    row = await trajectories.readable(session, trajectory_id, actor)
    drafts = await _drafts(session, row.id)
    current = origin.basis(trajectories.turns_of(row))
    names = await trajectories.user_names(session, {draft.requested_by for draft in drafts})
    return [serialize(draft, stale=draft.status in OPEN and draft.basis != current, requested_by=names.get(draft.requested_by or "")) for draft in reversed(drafts)]


async def detail(session: AsyncSession, actor: User, draft_id: str) -> dict[str, Any]:
    draft = await get_draft(session, draft_id)
    row = await trajectories.readable(session, draft.trajectory_id, actor)
    expire(draft)
    stale = draft.status in OPEN and draft.basis != origin.basis(trajectories.turns_of(row))
    names = await trajectories.user_names(session, {draft.requested_by})
    return serialize(draft, stale=stale, requested_by=names.get(draft.requested_by or ""))


# --------------------------------------------------------------------------- asking, accepting, rejecting
async def _model(session: AsyncSession, project: SftProject) -> ModelEntry:
    setting = project.drafting or {}
    if not setting.get("enabled") or not setting.get("model_id"):
        raise Conflict("Model-assisted drafting is switched off in this project.", details={"code": "DRAFTING_OFF"})
    try:
        return await usable_model(session, setting["model_id"])
    except Invalid as exc:
        raise Conflict(f"The model this project drafts with cannot be used: {exc.message}", details={"code": "DRAFT_MODEL"}) from exc


async def request(platform: PlatformContext, session: AsyncSession, actor: User, trajectory_id: str, *, revision: int | None = None) -> SftDraft:
    """Ask the project's model for the next assistant turn. The caller queues the job once this is stored."""
    row = await trajectories.editable(session, trajectory_id, actor, revision)
    project = await projects.get_project(session, row.project_id)
    entry = await _model(session, project)
    turns = trajectories.turns_of(row)
    if not _can_be_answered(turns):
        raise Conflict(
            "The next turn is the user's: a model drafts assistant turns only. Write what the user says first.",
            details={"code": "NOTHING_TO_ANSWER"},
        )
    pending = next((draft for draft in await _drafts(session, row.id) if draft.status in OPEN), None)
    if pending is not None:
        raise Conflict("This trajectory already has a draft that is not decided. Accept or reject it first.", details={"code": "DRAFT_PENDING", "draft_id": pending.id})
    draft = SftDraft(
        trajectory_id=row.id,
        project_id=project.id,
        requested_by=actor.id,
        model_id=entry.id,
        model_name=entry.display_name,
        model_label=f"{entry.provider}/{entry.model_identifier}",
        status="queued",
        basis=origin.basis(turns),
        thinking_mode=row.thinking_mode,
        usage={},
    )
    session.add(draft)
    await session.flush()
    trajectories.touch(row, actor)
    return draft


async def could_not_queue(platform: PlatformContext, draft_id: str) -> None:
    async with platform.session() as session:
        await session.execute(
            update(SftDraft)
            .where(SftDraft.id == draft_id, SftDraft.status == "queued")
            .values(status="failed", finished_at=utcnow(), error={"kind": "queue", "message": "The draft could not be handed to a worker."})
        )


async def accept(
    platform: PlatformContext, session: AsyncSession, actor: User, draft_id: str, *, turn: Any = None, revision: int | None = None
) -> tuple[SftDraft, SftTrajectory]:
    """Take a draft over as the next turn, as it is or as the author changed it (``turn``). Its calls run now.

    Who wrote what is decided here, by comparing with what the model wrote - not by what the request says.
    """
    draft = await get_draft(session, draft_id)
    row = await trajectories.editable(session, draft.trajectory_id, actor, revision)
    expire(draft)
    if draft.status != "ready":
        raise Conflict(f"This draft is {draft.status} and cannot be accepted.", details={"code": "DRAFT_NOT_READY", "status": draft.status})
    if origin.basis(trajectories.turns_of(row)) != draft.basis:
        raise Conflict(
            "The conversation changed since this draft was asked for, so it answers something that is no longer there. Reject it and ask again.",
            details={"code": "DRAFT_STALE"},
        )
    original: dict[str, Any] = dict(draft.original or {})
    if turn is None:
        data = {key: original[key] for key in ("content", "thinking", "tool_calls") if key in original}
    elif isinstance(turn, dict) and turn.get("role") in (None, "assistant"):
        data = dict(turn)
    else:
        raise Invalid("A draft is an assistant turn.")
    data["role"] = "assistant"
    taken: list[tuple[SftTurn, bool]] = []

    def label(new: SftTurn) -> None:
        taken.append((new, origin.label_accepted(new, original, thinking_mode=row.thinking_mode)))

    row = await trajectories.add_turn(platform, session, actor, row.id, data, label=label)
    new, changed = taken[0]
    draft.status = "edited" if changed else "accepted"
    draft.final, draft.origin, draft.turn_id = origin.payload(new), origin.labels(new), new.id
    draft.resolved_at, draft.resolved_by = utcnow(), actor.id
    return draft, row


async def reject(session: AsyncSession, actor: User, draft_id: str, reason: str = "") -> SftDraft:
    """Throw a draft away. Nothing of it enters the conversation; what the model wrote stays on record.

    A draft that is still being written is stopped instead: whatever the model answers is then ignored.
    """
    draft = await get_draft(session, draft_id)
    row = await trajectories.get_trajectory(session, draft.trajectory_id)
    if not view.may_work_on(row, actor):
        raise Forbidden("This trajectory belongs to someone else.")
    expire(draft)
    if draft.status not in OPEN:
        raise Conflict(f"This draft is {draft.status} already.", details={"code": "DRAFT_CLOSED", "status": draft.status})
    draft.status = "rejected" if draft.status == "ready" else "cancelled"
    draft.reason = reason.strip()
    draft.resolved_at, draft.resolved_by = utcnow(), actor.id
    return draft


async def models_of(session: AsyncSession, trajectory_ids: list[str]) -> dict[str, list[str]]:
    """trajectory id → the models whose drafts became turns of it."""
    found: dict[str, set[str]] = {}
    if trajectory_ids:
        rows = await session.execute(select(SftDraft.trajectory_id, SftDraft.model_name).where(SftDraft.trajectory_id.in_(trajectory_ids), SftDraft.status.in_(TAKEN)))
        for trajectory_id, name in rows.all():
            found.setdefault(trajectory_id, set()).add(name)
    return {trajectory_id: sorted(names) for trajectory_id, names in found.items()}


# --------------------------------------------------------------------------- the worker
@job("sft_draft")
async def write_draft(platform: PlatformContext, draft_id: str) -> str | None:
    """Carry out a queued draft. Returns how it ended, or ``None`` when there was nothing to do."""
    async with run_slots(platform):
        return await _write(platform, draft_id)


async def _store(platform: PlatformContext, draft_id: str, **values: Any) -> None:
    # Only while it is running: a draft the author stopped in the meantime stays stopped.
    async with platform.session() as session:
        await session.execute(update(SftDraft).where(SftDraft.id == draft_id, SftDraft.status == "running").values(**values))


def _error(kind: str, message: str) -> dict[str, Any]:
    return {"status": "failed", "error": {"kind": kind, "message": message}}


async def _write(platform: PlatformContext, draft_id: str) -> str | None:
    async with platform.session() as session:
        claim = update(SftDraft).where(SftDraft.id == draft_id, SftDraft.status == "queued").values(status="running", started_at=utcnow())
        result: Any = await session.execute(claim)
        if result.rowcount == 0:
            return None  # delivered twice, or stopped before it began
    values: dict[str, Any] = {}
    try:
        values = await _draft(platform, draft_id)
    except _Failed as exc:
        values = _error(exc.kind, str(exc))
    except (DomainError, EpisodeConfigError, GymPackageError, UntrustedPackageError) as exc:
        values = _error("setup_error", str(exc))
    except asyncio.CancelledError:
        values = _error("worker_interrupted", "The worker that was writing this draft was stopped.")
        raise
    except Exception as exc:  # noqa: BLE001 - never leave a draft stuck in "running"
        logger.exception("draft %s crashed", draft_id)
        values = _error("internal_error", f"Unexpected error while the draft was written: {type(exc).__name__}")
    finally:
        await asyncio.shield(_store(platform, draft_id, **values, finished_at=utcnow()))
    logger.info("draft finished", extra={"draft": draft_id, "status": values["status"]})
    return str(values["status"])


def _seen(env: Environment, system_message: str) -> tuple[str, list[ToolSpec]]:
    return conversation_system_message(env, system_message), env.tool_specs()


async def _draft(platform: PlatformContext, draft_id: str) -> dict[str, Any]:
    async with platform.session() as session:
        draft = await session.get(SftDraft, draft_id)
        row = await session.get(SftTrajectory, draft.trajectory_id) if draft is not None else None
        if draft is None or row is None:
            raise _Failed("setup_error", "The trajectory of this draft no longer exists.")
        turns = trajectories.turns_of(row)
        if origin.basis(turns) != draft.basis:
            raise _Failed("stale", "The conversation changed before the model began to write. Ask for the draft again.")
        entry = await usable_model(session, draft.model_id or "")
        model = to_model_config(platform, entry)
        model.context_window = default_context_window(entry)
        system_message = SftSettings.model_validate(row.settings).system_message or ""
        instructions, tools = await trajectories.on_copy(platform, session, row, lambda env: _seen(env, system_message))
        thinking_mode = row.thinking_mode
    if model.api_key is None and model.provider not in KEYLESS_PROVIDERS:
        raise _Failed("setup_error", f"No API key is stored for model {model.display_name!r}. Add one on the Models page.")
    secrets = (model.api_key,) if model.api_key else ()
    timeout = max(model.timeout_seconds, MIN_CALL_SECONDS)
    # One retry is possible, so the worker may be busy for two calls.
    await _store(platform, draft_id, deadline_at=utcnow() + timedelta(seconds=2 * timeout + GRACE_SECONDS))

    messages = [Message(role="system", content=instructions + (THINKING_NOTE if thinking_mode else "")), *messages_of(turns, thinking_mode=thinking_mode)]
    params = SamplingParams(temperature=model.temperature, max_output_tokens=model.max_output_tokens, timeout_seconds=timeout, extra=dict(model.extra_params))
    try:
        adapter = fit_to_tools(await resolve_adapter(model), len(tools))
    except ModelError as exc:
        raise _Failed("model_error", f"The model cannot be used: {redact_text(str(exc), secrets)}") from exc
    try:
        response = await _generate(adapter, messages, tools, params)
    except ModelError as exc:
        raise _Failed("model_error", f"Model provider error: {redact_text(str(exc), secrets)}") from exc
    finally:
        try:
            await adapter.aclose()
        except Exception:  # noqa: BLE001
            logger.warning("closing the model adapter failed", exc_info=True)

    written, unreadable = read_reply(response.message, thinking_mode=thinking_mode)
    if is_empty(written):
        raise _Failed("empty", "The model returned neither a text nor a tool call.")
    usage = response.usage
    return {
        "status": "ready",
        "original": written,
        "usage": {
            "tokens_in": usage.tokens_in,
            "tokens_out": usage.tokens_out,
            "reported": usage.reported,
            "estimated_cost": round(model.pricing.cost(usage.tokens_in, usage.tokens_out), 8),
            "duration_ms": round(response.latency_ms, 1),
            "resolved_model": response.resolved_model,
            "messages": len(messages),
            "tools": len(tools),
            #: Calls whose arguments the provider returned in a form that could not be read. They are left out.
            "unreadable_calls": unreadable,
            "thinking_note": thinking_mode,
        },
    }


async def _generate(adapter: ModelAdapter, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> Any:
    try:
        return await adapter.generate(messages, tools, params)
    except TransientModelError:
        await asyncio.sleep(1.0)
        return await adapter.generate(messages, tools, params)
