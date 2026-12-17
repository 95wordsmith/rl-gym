"""Chat sessions (D-69): a place to play with prompts, models and gyms. Nothing is scored.

A session has settings, a database copy of its own and a conversation. Each message is answered by a worker
(``execute.py``); in between, the copy stays as the conversation left it, so a follow-up goes on from there.

Settings come in two kinds. The model, the instructions, the tools and the limits can change between two
messages. The gym, the starting database, the seed, the clock and the acting user *are* the environment: changing
one of them starts the session over, because the conversation so far was about another world.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from rlgym_agent import conversation_system_message
from rlgym_core import (
    ActingPrincipal,
    EpisodeConfig,
    EpisodeSettings,
    GymRef,
    InitialStateRef,
    Limits,
    Message,
    SamplingOverrides,
    StepType,
    TaskDefinition,
    ToolPolicy,
    TrajectoryStep,
    to_iso,
)
from rlgym_envruntime import Environment, EpisodeConfigError, GymPackage
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import new_id, utcnow
from ..db_mgmt import instances
from ..errors import Conflict, DomainError, Forbidden, Invalid, NotFound
from ..events import chat_channel
from ..gym_mgmt import system_messages
from ..gym_mgmt.service import resolve_package, runnable_package
from ..model_mgmt.service import default_context_window, usable_model
from ..models import ChatEvent, ChatMessage, ChatSession, EnvInstance, ModelEntry, User
from ..task_mgmt import service as tasks

KIND = "chat"
#: Limits for one answer. Generous enough for real work, small enough to end a model that runs in circles.
CHAT_LIMITS = Limits(max_steps=20, max_tool_calls=40, max_seconds=900, max_tokens=1_000_000)
MAX_MESSAGE_CHARS = 100_000
#: What the environment is made from. Changing one of these needs a fresh database copy and conversation.
ENVIRONMENT_FIELDS = ("gym", "initial_state", "episode", "acting_principal_override")
FIELD_LABELS = {
    "model_id": "model",
    "gym": "gym",
    "initial_state": "starting database",
    "episode": "seed or clock",
    "acting_principal_override": "acting user",
    "system_message": "system message",
    "tool_policy": "tools",
    "limits": "limits",
    "sampling": "sampling",
    "context_window": "context window",
}
BUSY = "The model is still answering. Stop it first, or wait until it is done."
COPY_GONE = "The database copy of this session is gone. Reset the database to make a new one."


class ChatSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_id: str = Field(min_length=1, max_length=26)
    gym: GymRef
    initial_state: InitialStateRef = Field(default_factory=InitialStateRef)
    episode: EpisodeSettings = Field(default_factory=EpisodeSettings)
    acting_principal_override: ActingPrincipal | None = None
    #: Left out when a session is created: the gym's default system message. An empty text stays empty.
    system_message: str | None = Field(None, max_length=200_000)
    tool_policy: ToolPolicy = Field(default_factory=ToolPolicy)
    #: They apply to the answer to one message, not to the whole session.
    limits: Limits = Field(default_factory=lambda: CHAT_LIMITS.model_copy())
    sampling: SamplingOverrides = Field(default_factory=SamplingOverrides)
    #: Overrides the model's own context size for this session.
    context_window: int | None = Field(None, ge=1024, le=10_000_000)


def parse_settings(data: Any) -> ChatSettings:
    try:
        return ChatSettings.model_validate(data)
    except ValidationError as exc:
        errors = [
            {"path": ".".join(str(part) for part in error["loc"]), "message": error["msg"]}
            for error in exc.errors(include_url=False, include_input=False)
        ]
        summary = "; ".join(f"{e['path']}: {e['message']}" for e in errors[:5])
        raise Invalid(f"The settings are invalid: {summary}", details={"errors": errors}) from exc


def as_task(settings: ChatSettings, name: str = "Chat") -> TaskDefinition:
    """The settings in the shape the agent loop works with. There is no verifier and nothing is evaluated."""
    return TaskDefinition(
        name=name,
        gym=settings.gym,
        system_message=settings.system_message or "",
        user_prompt="(chat)",
        initial_state=settings.initial_state,
        acting_principal_override=settings.acting_principal_override,
        episode=settings.episode,
        limits=settings.limits,
        tool_policy=settings.tool_policy,
        sampling=settings.sampling,
    )


def context_window_for(settings: ChatSettings, entry: ModelEntry) -> int | None:
    return settings.context_window or default_context_window(entry)


def changed_fields(before: ChatSettings, after: ChatSettings) -> list[str]:
    return [name for name in ChatSettings.model_fields if getattr(before, name) != getattr(after, name)]


def _named(fields: list[str]) -> str:
    names = [FIELD_LABELS[name] for name in fields]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


async def _checked(
    platform: PlatformContext, session: AsyncSession, settings: ChatSettings, *, with_model: bool = True
) -> tuple[ChatSettings, GymPackage, InitialStateRef]:
    """Complete the settings (gym version, seed database, system message) and refuse what cannot work."""
    if with_model:
        await usable_model(session, settings.model_id)
    settings = settings.model_copy(deep=True)
    package = await runnable_package(platform, session, settings.gym.id, settings.gym.version)
    settings.gym.version = package.version
    if settings.initial_state.type == "gym_default":
        # "The default" can be another database tomorrow; this session keeps the one it began with.
        settings.initial_state = InitialStateRef(type="seed_database", seed_id=platform.envs.seeds.default_id(package))
    if settings.system_message is None:
        settings.system_message = (await system_messages.describe(session, package))["content"]
    problems = tasks.gym_problems(as_task(settings), package)
    if problems:
        raise Invalid("; ".join(problems), details={"errors": [{"path": "tool_policy", "message": problem} for problem in problems]})
    ref, _ = await tasks.resolve_initial_state(platform, session, settings.initial_state, package)
    return settings, package, ref


# --------------------------------------------------------------------------- access
async def get_session(session: AsyncSession, session_id: str) -> ChatSession:
    row = await session.get(ChatSession, session_id)
    if row is None:
        raise NotFound(f"Chat session {session_id!r} was not found.")
    return row


def may_change(row: ChatSession, actor: User) -> bool:
    return actor.role != "viewer" and (row.created_by == actor.id or actor.role == "admin")


async def _own(session: AsyncSession, session_id: str, actor: User, *, idle: bool = True) -> ChatSession:
    row = await get_session(session, session_id)
    if not may_change(row, actor):
        raise Forbidden("This chat session belongs to someone else. Duplicate it to go on with its settings.")
    if idle and row.status != "idle":
        raise Conflict(BUSY, details={"code": "BUSY"})
    return row


# --------------------------------------------------------------------------- the database copy
def _facts(env: Environment) -> dict[str, Any]:
    status = env.status
    return {
        "gym_name": env.package.manifest.name,
        "package_hash": env.package.package_hash,
        "principal": env.describe()["principal"],
        "start_time": to_iso(status.initial_time),
        "initial_state_hash": status.initial_snapshot_hash,
    }


async def _build_copy(
    platform: PlatformContext, session: AsyncSession, row: ChatSession, settings: ChatSettings, package: GymPackage, ref: InitialStateRef
) -> None:
    """Give the session a fresh copy of its starting database, in the place of the one it has."""
    config = EpisodeConfig(
        initial_time=settings.episode.initial_time,
        acting_principal_override=settings.acting_principal_override,
        # The limits of an answer are counted by the agent loop; the episode itself stays open.
        limits=instances.EXPLORER_LIMITS,
        tool_policy=settings.tool_policy,
        enforce_step_limit=False,
    )
    instance_id = f"chat_{new_id().lower()}"
    label = f"Chat {row.id}"

    def build() -> dict[str, Any]:
        env = platform.envs.create(package.id, package.version, instance_id=instance_id, kind=KIND, label=label)
        try:
            env.reset(seed=settings.episode.seed, initial_state=ref, episode_config=config)
            return _facts(env)
        except BaseException:
            env.release()
            platform.envs.delete(instance_id)
            raise
        finally:
            env.release()

    try:
        facts = await asyncio.to_thread(build)
    except EpisodeConfigError as exc:
        raise Invalid(str(exc)) from exc
    await _drop_copy(platform, session, row)
    session.add(EnvInstance(id=instance_id, gym_id=package.id, gym_version=package.version, kind=KIND, label=label, created_by=row.created_by))
    row.instance_id = instance_id
    row.environment = facts
    row.gym_id, row.gym_version = package.id, package.version


async def _drop_copy(platform: PlatformContext, session: AsyncSession, row: ChatSession) -> None:
    if not row.instance_id:
        return
    instance = await session.get(EnvInstance, row.instance_id)
    async with instances.instance_lock(platform, row.instance_id):
        await asyncio.to_thread(platform.envs.delete, row.instance_id)
    if instance is not None:
        instance.status, instance.deleted_at = "deleted", utcnow()
    platform.extras.get("instance_locks", {}).pop(row.instance_id, None)
    row.instance_id = None


async def _has_copy(platform: PlatformContext, row: ChatSession) -> bool:
    return bool(row.instance_id) and await asyncio.to_thread(platform.envs.exists, row.instance_id)


# --------------------------------------------------------------------------- events and history
def event_row(session_id: str, turn: int, step: TrajectoryStep, payload: dict[str, Any] | None = None) -> ChatEvent:
    return ChatEvent(
        session_id=session_id,
        seq=step.seq,
        turn=turn,
        step=step.step,
        type=step.type.value,
        tool_name=step.tool_name,
        status=step.status,
        timestamp=step.timestamp,
        duration_ms=step.duration_ms,
        payload={**(payload or step.model_dump(mode="json")), "turn": turn},
    )


def _note(
    session: AsyncSession, row: ChatSession, step_type: StepType, content: str, *, status: str | None = None, data: dict[str, Any] | None = None
) -> None:
    row.last_seq += 1
    step = TrajectoryStep(seq=row.last_seq, type=step_type, timestamp=utcnow(), content=content, status=status, data=data)
    session.add(event_row(row.id, row.turns, step))


async def history(session: AsyncSession, session_id: str, model_label: str | None = None) -> list[Message]:
    """The conversation as it is sent to ``model_label``. Opaque provider data goes back only to the model that wrote it."""
    statement = select(ChatMessage).where(ChatMessage.session_id == session_id).order_by(ChatMessage.position)
    messages = []
    for row in (await session.scalars(statement)).all():
        message = Message.model_validate(row.payload)
        if row.model_label != model_label:
            message.provider_state = None
        messages.append(message)
    return messages


async def next_position(session: AsyncSession, session_id: str) -> int:
    last = await session.scalar(select(func.max(ChatMessage.position)).where(ChatMessage.session_id == session_id))
    return 1 if last is None else int(last) + 1


async def _forget(session: AsyncSession, row: ChatSession) -> None:
    """Delete the conversation and everything recorded about it."""
    await session.execute(delete(ChatMessage).where(ChatMessage.session_id == row.id))
    await session.execute(delete(ChatEvent).where(ChatEvent.session_id == row.id))
    row.turns = row.steps = row.tool_calls = row.tokens_in = row.tokens_out = row.last_seq = 0
    row.estimated_cost = 0.0
    row.context_tokens = row.last_turn = row.last_message_at = None
    row.generation += 1


# --------------------------------------------------------------------------- lifecycle
async def create(platform: PlatformContext, session: AsyncSession, actor: User, data: Any, *, name: str = "") -> ChatSession:
    settings, package, ref = await _checked(platform, session, parse_settings(data))
    stored = settings.model_dump(mode="json")
    row = ChatSession(
        id=new_id(),
        name=name.strip()[:200],
        gym_id=package.id,
        gym_version=package.version,
        model_id=settings.model_id,
        settings=stored,
        original_settings=stored,
        environment={},
        status="idle",
        control="none",
        generation=0,
        turns=0,
        steps=0,
        tool_calls=0,
        tokens_in=0,
        tokens_out=0,
        estimated_cost=0.0,
        last_seq=0,
        created_by=actor.id,
    )
    await _build_copy(platform, session, row, settings, package, ref)
    session.add(row)
    await session.flush()
    return row


async def duplicate(platform: PlatformContext, session: AsyncSession, actor: User, session_id: str) -> ChatSession:
    """A new session with the same settings and an untouched database. The conversation is not copied."""
    source = await get_session(session, session_id)
    name = f"{source.name} (copy)" if source.name else ""
    return await create(platform, session, actor, source.settings, name=name)


async def _apply(platform: PlatformContext, session: AsyncSession, row: ChatSession, wanted: ChatSettings, *, start_over: bool) -> None:
    """Put other settings into effect."""
    present = ChatSettings.model_validate(row.settings)
    settings, package, ref = await _checked(platform, session, wanted)
    changed = changed_fields(present, settings)
    rebuild = [name for name in changed if name in ENVIRONMENT_FIELDS]
    if rebuild and row.turns and not start_over:
        raise Conflict(
            f"Another {_named(rebuild)} means another environment: the conversation and its changes to the database would be deleted.",
            details={"code": "STARTS_OVER", "fields": rebuild},
        )
    if rebuild:
        if row.turns:
            await _forget(session, row)
        await _build_copy(platform, session, row, settings, package, ref)
    elif "tool_policy" in changed and await _has_copy(platform, row):
        await instances.with_env(platform, row.instance_id or "", None, lambda env: env.set_tool_policy(settings.tool_policy))
    row.settings = settings.model_dump(mode="json")
    row.model_id = settings.model_id
    if changed and not rebuild and row.turns:
        _note(session, row, StepType.system_event, f"Settings changed: {_named(changed)}.", status="settings_changed", data={"changed": changed})


async def change(
    platform: PlatformContext,
    session: AsyncSession,
    actor: User,
    session_id: str,
    *,
    name: str | None = None,
    settings: Any = None,
    start_over: bool = False,
) -> ChatSession:
    row = await _own(session, session_id, actor, idle=settings is not None)
    if name is not None:
        row.name = name.strip()[:200]
    if settings is not None:
        await _apply(platform, session, row, parse_settings(settings), start_over=start_over)
    await session.flush()
    return row


async def reset(
    platform: PlatformContext,
    session: AsyncSession,
    actor: User,
    session_id: str,
    *,
    database: bool = False,
    settings: bool = False,
    conversation: bool = False,
) -> ChatSession:
    """Take parts of a session back to the beginning: its database, its settings, its conversation, or all of it."""
    if not (database or settings or conversation):
        raise Invalid("Choose what to reset: the database, the settings or the conversation.")
    row = await _own(session, session_id, actor)
    before = row.instance_id
    if settings:
        await _apply(platform, session, row, ChatSettings.model_validate(row.original_settings), start_over=database and conversation)
    if conversation and (row.turns or row.last_seq):
        await _forget(session, row)
    if database and row.instance_id == before:
        # The database does not need the model, which may have been removed in the meantime.
        checked, package, ref = await _checked(platform, session, ChatSettings.model_validate(row.settings), with_model=False)
        await _build_copy(platform, session, row, checked, package, ref)
        if row.turns:
            # The model is not told: what it sees stays exactly what the page shows.
            _note(session, row, StepType.system_event, "The database was reset to its starting state. The model was not told.", status="database_reset")
    await session.flush()
    return row


async def remove(platform: PlatformContext, session: AsyncSession, actor: User, session_id: str) -> None:
    row = await _own(session, session_id, actor)
    await _drop_copy(platform, session, row)
    await _forget(session, row)
    await session.delete(row)
    await session.flush()


# --------------------------------------------------------------------------- messages
async def _queue(session: AsyncSession, row: ChatSession, **values: Any) -> None:
    """idle → queued, exactly once: of two messages sent at the same moment only one is taken."""
    await session.flush()
    statement = update(ChatSession).where(ChatSession.id == row.id, ChatSession.status == "idle").values(status="queued", control="none", **values)
    result: Any = await session.execute(statement.execution_options(synchronize_session=False))
    if result.rowcount == 0:
        raise Conflict(BUSY, details={"code": "BUSY"})
    await session.refresh(row)


def _title(text: str) -> str:
    line = next((line.strip() for line in text.splitlines() if line.strip()), "")
    return line if len(line) <= 70 else line[:69].rstrip() + "…"


async def send(session: AsyncSession, actor: User, session_id: str, content: str) -> ChatSession:
    """Add a message. After committing, the caller enqueues ``execute_chat_turn`` for the returned ``turns``."""
    text = content.strip()
    if not text:
        raise Invalid("Write a message first.", details={"field": "content"})
    if len(text) > MAX_MESSAGE_CHARS:
        raise Invalid(f"A message can have at most {MAX_MESSAGE_CHARS:,} characters.", details={"field": "content"})
    row = await _own(session, session_id, actor)
    await usable_model(session, row.model_id or "")
    await _queue(session, row, turns=ChatSession.turns + 1, last_message_at=utcnow())
    row.name = row.name or _title(text)
    row.last_turn = None
    _note(session, row, StepType.user_message, text)
    message = Message(role="user", content=text)
    session.add(
        ChatMessage(
            session_id=row.id,
            position=await next_position(session, row.id),
            turn=row.turns,
            role=message.role,
            payload=message.model_dump(mode="json", exclude_none=True),
        )
    )
    await session.flush()
    return row


async def resume(session: AsyncSession, actor: User, session_id: str) -> ChatSession:
    """Let the model go on with the last message after a limit, a stop or an error."""
    row = await _own(session, session_id, actor)
    if row.turns == 0 or (row.last_turn or {}).get("status") == "answered":
        raise Conflict("There is nothing to continue: the last message was answered. Write the next one.")
    await usable_model(session, row.model_id or "")
    await _queue(session, row)
    return row


async def stop(session: AsyncSession, actor: User, session_id: str) -> ChatSession:
    row = await _own(session, session_id, actor, idle=False)
    # A worker may take the message up at this very moment, so each change names the state it starts from.
    stopped = {"status": "stopped", "reason": None, "turn": row.turns}
    waiting = update(ChatSession).where(ChatSession.id == row.id, ChatSession.status == "queued").values(status="idle", last_turn=stopped)
    result: Any = await session.execute(waiting.execution_options(synchronize_session=False))
    if result.rowcount == 0:
        running = update(ChatSession).where(ChatSession.id == row.id, ChatSession.status == "running").values(control="cancel")
        await session.execute(running.execution_options(synchronize_session=False))
    await session.refresh(row)
    if result.rowcount:
        _note(session, row, StepType.system_event, "Stopped before the model began.", status="stopped")
        await session.flush()
    return row


# --------------------------------------------------------------------------- reading
async def list_sessions(
    session: AsyncSession, actor: User, *, mine: bool = True, q: str | None = None, gym_id: str | None = None, limit: int = 200
) -> list[dict[str, Any]]:
    statement = (
        select(ChatSession, User.name, ModelEntry.display_name)
        .outerjoin(User, User.id == ChatSession.created_by)
        .outerjoin(ModelEntry, ModelEntry.id == ChatSession.model_id)
        .order_by(func.coalesce(ChatSession.last_message_at, ChatSession.created_at).desc(), ChatSession.id.desc())
        .limit(limit)
    )
    if mine:
        statement = statement.where(ChatSession.created_by == actor.id)
    if gym_id:
        statement = statement.where(ChatSession.gym_id == gym_id)
    if q and q.strip():
        pattern = "%" + q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        statement = statement.where(or_(ChatSession.name.ilike(pattern, escape="\\"), ChatSession.gym_id.ilike(pattern, escape="\\")))
    return [serialize(row, actor, owner=owner, model_name=model) for row, owner, model in (await session.execute(statement)).all()]


def progress(row: ChatSession) -> dict[str, Any]:
    """What changes while an answer is written; the live stream sends this."""
    return {
        "id": row.id,
        "name": row.name,
        "status": row.status,
        "stopping": row.status == "running" and row.control == "cancel",
        "generation": row.generation,
        "turns": row.turns,
        "steps": row.steps,
        "tool_calls": row.tool_calls,
        "tokens_in": row.tokens_in,
        "tokens_out": row.tokens_out,
        "estimated_cost": row.estimated_cost,
        "context_tokens": row.context_tokens,
        "last_seq": row.last_seq,
        "last_turn": row.last_turn,
        "last_message_at": row.last_message_at,
    }


def serialize(row: ChatSession, actor: User, *, owner: str | None = None, model_name: str | None = None) -> dict[str, Any]:
    return {
        **progress(row),
        "gym_id": row.gym_id,
        "gym_version": row.gym_version,
        "gym_name": (row.environment or {}).get("gym_name") or row.gym_id,
        "model_id": row.model_id,
        "model_name": model_name,
        "instance_id": row.instance_id,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
        "created_by": row.created_by,
        "created_by_name": owner,
        "can_change": may_change(row, actor),
    }


async def detail(platform: PlatformContext, session: AsyncSession, actor: User, session_id: str) -> dict[str, Any]:
    row = await get_session(session, session_id)
    settings = ChatSettings.model_validate(row.settings)
    entry = await session.get(ModelEntry, row.model_id) if row.model_id else None
    owner = await session.get(User, row.created_by) if row.created_by else None
    problems: list[str] = []
    if entry is None:
        problems.append("The model of this session no longer exists. Choose another one in the settings.")
    elif not entry.enabled:
        problems.append(f"Model {entry.display_name} is disabled.")
    try:
        resolve_package(platform, row.gym_id, row.gym_version)
    except DomainError as exc:
        problems.append(exc.message)
    if not await _has_copy(platform, row):
        problems.append(COPY_GONE)
    return {
        **serialize(row, actor, owner=owner.name if owner else None, model_name=entry.display_name if entry else None),
        "provider": entry.provider if entry else None,
        "settings": settings.model_dump(mode="json"),
        "original_settings": row.original_settings,
        "settings_changed": changed_fields(ChatSettings.model_validate(row.original_settings), settings),
        "environment": row.environment,
        "context_window": context_window_for(settings, entry) if entry else settings.context_window,
        "problems": problems,
    }


def _visible(messages: list[Message]) -> list[dict[str, Any]]:
    return [message.model_dump(mode="json", exclude_defaults=True, exclude={"provider_state"}) for message in messages]


async def seen_by_the_model(platform: PlatformContext, session: AsyncSession, session_id: str) -> dict[str, Any]:
    """Everything the next model call would contain: the instructions, the tools and the history."""
    row = await get_session(session, session_id)
    settings = ChatSettings.model_validate(row.settings)
    if not await _has_copy(platform, row):
        raise Conflict(COPY_GONE)

    def look(env: Environment) -> tuple[str, list[dict[str, Any]]]:
        read_only = {tool.name: tool.read_only for tool in env.executor.exposed_tools()}
        specs = [{**spec.model_dump(mode="json"), "read_only": read_only.get(spec.name, True)} for spec in env.tool_specs()]
        return conversation_system_message(env, settings.system_message or ""), specs

    system_message, tools = await instances.with_env(platform, row.instance_id or "", None, look)
    return {"system_message": system_message, "tools": tools, "messages": _visible(await history(session, row.id))}


async def events_after(session: AsyncSession, session_id: str, after_seq: int = 0, limit: int = 1000) -> list[dict[str, Any]]:
    statement = select(ChatEvent.payload).where(ChatEvent.session_id == session_id, ChatEvent.seq > after_seq).order_by(ChatEvent.seq).limit(limit)
    return [dict(payload) for payload in (await session.scalars(statement)).all()]


async def export(platform: PlatformContext, session: AsyncSession, actor: User, session_id: str) -> dict[str, Any]:
    """The complete session as one JSON document."""
    return {
        "session": await detail(platform, session, actor, session_id),
        "events": await events_after(session, session_id, limit=1_000_000),
        "messages": _visible(await history(session, session_id)),
    }


async def notify(platform: PlatformContext, session_id: str) -> None:
    await platform.bus.publish(chat_channel(session_id), {"session_id": session_id})


async def stream(platform: PlatformContext, session_id: str, after_seq: int = 0, *, heartbeat_seconds: float = 15.0) -> AsyncIterator[dict[str, Any]]:
    """Live events while an answer is written. Ends when the session is idle and everything was sent.

    Like the stream of a run it reads from the database and is only woken by the bus: nothing is lost or repeated.
    """
    last_seq = after_seq
    last_status: tuple[str, str] | None = None
    waited = 0.0
    async with platform.bus.subscribe(chat_channel(session_id)) as subscription:
        while True:
            async with platform.sessions() as session:
                row = await session.get(ChatSession, session_id)
                if row is None:
                    yield {"kind": "end", "reason": "not_found"}
                    return
                events = await events_after(session, session_id, last_seq)
                status, summary = (row.status, row.control), progress(row)
            for event in events:
                last_seq = max(last_seq, int(event.get("seq", 0)))
                yield {"kind": "event", "seq": event.get("seq"), "event": event}
            if status != last_status or events:
                last_status = status
                yield {"kind": "status", "session": summary}
                waited = 0.0
            if status[0] == "idle" and not events:
                yield {"kind": "end", "reason": "idle", "last_seq": last_seq}
                return
            if events:
                continue
            if not await subscription.wait(1.0):
                waited += 1.0
                if waited >= heartbeat_seconds:
                    waited = 0.0
                    yield {"kind": "ping"}
