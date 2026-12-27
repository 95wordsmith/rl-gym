"""Worker side of a chat session: write the answer to one message.

The job takes up the session's database copy as the last answer left it, lets the model work until it replies,
and stores every event and every message as it happens. It shares the worker's run slots with runs.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Any

from rlgym_agent import ConversationRunner, TurnOutcome, not_executed, open_calls
from rlgym_core import Message, ModelConfig, StepType, TrajectoryStep, utcnow
from rlgym_envruntime import (
    Environment,
    EpisodeConfigError,
    EpisodeStateError,
    GymPackageError,
    InstanceNotFound,
    UntrustedPackageError,
)
from rlgym_providers import ModelAdapter, ModelError, fit_to_tools
from sqlalchemy import select, update

from ..context import PlatformContext
from ..errors import DomainError
from ..events import chat_channel
from ..gym_mgmt.service import resolve_package
from ..jobs import job
from ..model_mgmt.service import KEYLESS_PROVIDERS, to_model_config, usable_model
from ..models import ChatMessage, ChatSession, EnvInstance
from ..run_mgmt.execute import RunSetupError, build_adapter, run_slots
from ..run_mgmt.sink import DbRunControl
from ..security import redact_text, scrub_secrets
from .service import (
    COPY_GONE,
    ChatSettings,
    as_task,
    context_window_for,
    event_row,
    history,
    next_position,
)

logger = logging.getLogger("rlgym.platform.chat")

#: An answer whose worker has not reported for this long is considered lost.
STALE_SECONDS = 180.0


class ChatRecorder:
    """Stores the events (for people) and the messages (for the model) of one answer, then wakes the page."""

    def __init__(self, platform: PlatformContext, session_id: str, turn: int, *, seq: int, position: int, model_label: str, secrets: tuple[str, ...] = ()) -> None:
        self.platform = platform
        self.session_id = session_id
        self.turn = turn
        self.seq = seq
        self.position = position
        self.model_label = model_label
        self.secrets = secrets

    async def emit(self, step: TrajectoryStep) -> TrajectoryStep:
        self.seq += 1
        step.seq = self.seq
        payload = scrub_secrets(step.model_dump(mode="json"), self.secrets)
        values: dict[str, Any] = {"last_seq": self.seq, "heartbeat_at": utcnow()}
        data = step.data or {}
        if step.type == StepType.agent_message:
            used = (step.tokens_in or 0) + (step.tokens_out or 0)
            values.update(
                steps=ChatSession.steps + 1,
                tokens_in=ChatSession.tokens_in + (step.tokens_in or 0),
                tokens_out=ChatSession.tokens_out + (step.tokens_out or 0),
                estimated_cost=ChatSession.estimated_cost + float(data.get("estimated_cost") or 0.0),
            )
            if used:
                values["context_tokens"] = used
        elif step.type == StepType.tool_result:
            values["tool_calls"] = ChatSession.tool_calls + 1
        async with self.platform.session() as session:
            session.add(event_row(self.session_id, self.turn, step, payload))
            await session.execute(update(ChatSession).where(ChatSession.id == self.session_id).values(**values))
        await self.platform.bus.publish(chat_channel(self.session_id), {"seq": self.seq})
        return step

    async def remember(self, message: Message) -> None:
        async with self.platform.session() as session:
            session.add(
                ChatMessage(
                    session_id=self.session_id,
                    position=self.position,
                    turn=self.turn,
                    role=message.role,
                    model_label=self.model_label if message.role == "assistant" else None,
                    payload=message.model_dump(mode="json", exclude_none=True),
                )
            )
        self.position += 1


@job("execute_chat_turn")
async def execute_chat_turn(platform: PlatformContext, session_id: str, turn: int) -> str | None:
    """Answer message ``turn``. Returns how it ended, or ``None`` when there was nothing to do."""
    async with run_slots(platform):
        return await _execute(platform, session_id, turn)


async def _execute(platform: PlatformContext, session_id: str, turn: int) -> str | None:
    # ---- 1. claim the message: a job that was delivered twice, or whose message was stopped, must do nothing
    setup_error: str | None = None
    config: ModelConfig | None = None
    async with platform.session() as session:
        now = utcnow()
        claim = (
            update(ChatSession)
            .where(ChatSession.id == session_id, ChatSession.status == "queued", ChatSession.turns == turn)
            .values(status="running", heartbeat_at=now)
        )
        result: Any = await session.execute(claim)
        if result.rowcount == 0:
            return None
        row = await session.get(ChatSession, session_id, populate_existing=True)
        assert row is not None
        settings = ChatSettings.model_validate(row.settings)
        instance_id, seq, name = row.instance_id, row.last_seq, row.name or "Chat"
        try:
            entry = await usable_model(session, settings.model_id)
            config = to_model_config(platform, entry)
            config.context_window = context_window_for(settings, entry)
            if config.api_key is None and config.provider not in KEYLESS_PROVIDERS:
                setup_error = f"No API key is stored for model {entry.display_name!r}. Add one on the Models page."
        except DomainError as exc:
            setup_error = exc.message
        except Exception as exc:  # noqa: BLE001 - e.g. the encryption key changed
            setup_error = f"The model configuration could not be loaded: {type(exc).__name__}"
        label = config.label if config else ""
        messages = await history(session, session_id, label)
        position = await next_position(session, session_id)
    await platform.bus.publish(chat_channel(session_id), {"status": "running"})

    secrets = (config.api_key,) if config and config.api_key else ()
    recorder = ChatRecorder(platform, session_id, turn, seq=seq, position=position, model_label=label, secrets=secrets)
    env: Environment | None = None
    adapter: ModelAdapter | None = None
    runner: ConversationRunner | None = None
    outcome: TurnOutcome | None = None

    async def fail(kind: str, message: str) -> TurnOutcome:
        message = redact_text(message, secrets)
        await recorder.emit(TrajectoryStep(step=runner.turn if runner else 0, timestamp=utcnow(), type=StepType.error, content=message, status="fatal", data={"kind": kind}))
        return TurnOutcome(status="error", error={"kind": kind, "message": message})

    try:
        # A worker that died half-way can leave tool calls without a result; providers refuse such a history.
        for call in open_calls(messages):
            messages.append(not_executed(call))
            await recorder.remember(messages[-1])
        if config is None or setup_error is not None:
            outcome = await fail("setup_error", setup_error or "The model configuration could not be loaded.")
        else:
            # ---- 2. the environment as it is, and the model
            task = as_task(settings, name)
            package = resolve_package(platform, settings.gym.id, settings.gym.version)
            adapter = await build_adapter(config, task)
            env = await asyncio.to_thread(platform.envs.open, instance_id or "")
            runner = ConversationRunner(
                env=env,
                adapter=adapter,
                task=task,
                model=config,
                sink=recorder,
                remember=recorder.remember,
                control=DbRunControl(platform, session_id, table=ChatSession),
            )
            prepared = await asyncio.to_thread(runner.open)
            adapter = runner.adapter = fit_to_tools(adapter, len(prepared.tool_specs))
            note = getattr(adapter, "tool_mode_note", None)
            await recorder.emit(
                TrajectoryStep(
                    step=0,
                    timestamp=utcnow(),
                    type=StepType.system_event,
                    status="started",
                    content=f"{config.display_name} is answering message {turn}." + (f" Note: {note}" if note else ""),
                    env_time=env.clock().now(),
                    data={
                        "model": config.label,
                        "gym": package.ref,
                        "tool_mode": getattr(adapter, "effective_tool_mode", "native"),
                        "tool_mode_note": note,
                        "context_window": config.context_window,
                        "temperature": settings.sampling.temperature if settings.sampling.temperature is not None else config.temperature,
                        "limits": settings.limits.model_dump(),
                        "tools": [spec.name for spec in prepared.tool_specs],
                        "system_message": prepared.system_message,
                    },
                )
            )
            # ---- 3. the answer
            outcome = await runner.respond(messages)
    except InstanceNotFound:
        outcome = await fail("setup_error", COPY_GONE)
    except EpisodeStateError as exc:
        outcome = await fail("environment_over", f"The environment of this session cannot go on: {exc}. Reset the database to continue.")
    except (RunSetupError, EpisodeConfigError, GymPackageError, UntrustedPackageError, DomainError) as exc:
        outcome = await fail("setup_error", str(exc))
    except ModelError as exc:
        outcome = await fail("model_error", f"Model provider error: {exc}")
    except asyncio.CancelledError:
        outcome = await asyncio.shield(fail("worker_interrupted", "The worker that was writing this answer was stopped."))
        raise
    except Exception as exc:  # noqa: BLE001 - never leave a session stuck in "running"
        logger.exception("chat answer crashed")
        outcome = await fail("internal_error", f"Unexpected error while writing the answer: {type(exc).__name__}: {exc}")
    finally:
        if adapter is not None:
            try:
                await adapter.aclose()
            except Exception:  # noqa: BLE001
                logger.warning("closing the model adapter failed", exc_info=True)
        if env is not None:
            await asyncio.shield(asyncio.to_thread(env.release))
        if outcome is not None:
            await asyncio.shield(_finish(platform, session_id, turn, outcome, config))
    return outcome.status if outcome is not None else None


async def _finish(platform: PlatformContext, session_id: str, turn: int, outcome: TurnOutcome, config: ModelConfig | None) -> None:
    async with platform.session() as session:
        row = await session.get(ChatSession, session_id)
        if row is None:
            return
        now = utcnow()
        row.status, row.control, row.heartbeat_at = "idle", "none", now
        row.last_turn = {**asdict(outcome), "turn": turn, "model": config.label if config else None, "finished_at": now.isoformat()}
        if row.instance_id and (instance := await session.get(EnvInstance, row.instance_id)) is not None:
            instance.last_used_at = now
    await platform.bus.publish(chat_channel(session_id), {"status": "idle"})
    logger.info("chat answer finished", extra={"session": session_id, "turn": turn, "status": outcome.status, "steps": outcome.steps})


async def reap_stale_chats(platform: PlatformContext, *, now: datetime | None = None, stale_seconds: float = STALE_SECONDS) -> list[str]:
    """Free sessions whose worker died in the middle of an answer."""
    now = now or utcnow()
    cutoff = now - timedelta(seconds=stale_seconds)
    reaped: list[str] = []
    async with platform.session() as session:
        for row in (await session.scalars(select(ChatSession).where(ChatSession.status == "running"))).all():
            if row.heartbeat_at is not None and row.heartbeat_at > cutoff:
                continue
            message = "The worker that was writing this answer stopped responding."
            row.status, row.control = "idle", "none"
            row.last_turn = {"status": "error", "turn": row.turns, "error": {"kind": "worker_lost", "message": message}}
            row.last_seq += 1
            step = TrajectoryStep(seq=row.last_seq, timestamp=now, type=StepType.error, content=message, status="fatal", data={"kind": "worker_lost"})
            session.add(event_row(row.id, row.turns, step))
            reaped.append(row.id)
    for session_id in reaped:
        await platform.bus.publish(chat_channel(session_id), {"status": "idle"})
    return reaped
