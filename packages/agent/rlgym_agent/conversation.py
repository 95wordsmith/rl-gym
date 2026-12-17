"""Conversations with an agent (chat sessions).

A run is one closed episode: a prompt, the work, an evaluation. A conversation keeps its episode open: the model
works with the tools until it replies without calling one, and the next message goes on with the same history and
the same database. Nothing is evaluated.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from rlgym_core import Message, StepResult, StepType, TerminationReason, ToolCall, ToolSpec, to_iso
from rlgym_envruntime import Environment

from .engine import EpisodeRunner, PreparedEpisode, _Cancelled, _Fatal, _Stopped, _Truncated
from .prompts import assemble_system_message

#: Told to the model for a tool call that was requested but never carried out.
NOT_EXECUTED = "NOT_EXECUTED"

TurnStatus = Literal["answered", "limit", "stopped", "error"]


@dataclass
class TurnOutcome:
    """How the answer to one message ended."""

    status: TurnStatus
    #: For ``limit``: ``max_steps``, ``max_tool_calls``, ``timeout``, ``token_limit`` or ``environment``.
    reason: str | None = None
    error: dict[str, Any] | None = None
    answer: str | None = None
    steps: int = 0
    tool_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    estimated_cost: float = 0.0
    duration_ms: float = 0.0


def open_calls(messages: Sequence[Message]) -> list[ToolCall]:
    """Tool calls of the last reply that have no result yet."""
    answered: set[str | None] = set()
    for message in reversed(messages):
        if message.role == "tool":
            answered.add(message.tool_call_id)
        elif message.role == "assistant":
            return [call for call in message.tool_calls if call.id not in answered]
        else:
            break
    return []


def not_executed(call: ToolCall) -> Message:
    """Providers refuse a history in which a tool call has no result, which happens when a reply is interrupted."""
    error = {"code": NOT_EXECUTED, "message": "The reply was interrupted before this tool call was carried out. Nothing was changed by it.", "details": {}}
    return Message(role="tool", tool_call_id=call.id, name=call.name, content=json.dumps({"ok": False, "error": error}))


def conversation_system_message(env: Environment, system_message: str) -> str:
    """The instructions as the model sees them. They name the start of the episode, so they stay the same from message to message."""
    status = env.status
    info = env.describe()
    return assemble_system_message(
        system_message,
        manifest=env.package.manifest,
        instructions=env.package.instructions,
        principal=info["principal"],
        current_time=to_iso(status.initial_time),
        writes_allowed=status.config.tool_policy.allow_writes,
        conversation=True,
    )


class ConversationRunner(EpisodeRunner):
    """Answers one message. The task's limits apply to this one answer, not to the whole conversation."""

    def __init__(self, *, remember: Callable[[Message], Awaitable[None]], **options: Any) -> None:
        super().__init__(**options)
        self._store = remember
        self._calls = 0

    def open(self) -> PreparedEpisode:
        """Take up the environment as it is, without a reset. Blocking: call it on a worker thread."""
        info = self.env.describe()
        specs: list[ToolSpec] = self.env.tool_specs()
        self.prepared = PreparedEpisode(
            system_message=conversation_system_message(self.env, self.task.system_message),
            user_prompt="",
            tool_specs=specs,
            initial_state_hash=self.env.status.initial_snapshot_hash,
            principal=info["principal"],
            environment=info,
        )
        return self.prepared

    async def respond(self, history: Sequence[Message]) -> TurnOutcome:
        """Work on the last message of ``history`` until the model answers, a limit is reached or somebody stops it."""
        if self.prepared is None:
            await asyncio.to_thread(self.open)
        assert self.prepared is not None
        self._started = self._monotonic()
        messages = [Message(role="system", content=self.prepared.system_message), *history]
        try:
            try:
                final = await self._loop(messages)
                if isinstance(final, Message):
                    return self._turn("answered", answer=final.content or "")
                return self._turn("limit", reason="environment")
            except _Truncated as exc:
                await self._emit(StepType.system_event, content=f"Limit reached: {exc.reason.value}.", status="truncated", data={"reason": exc.reason.value})
                return self._turn("limit", reason=exc.reason.value)
            except (_Stopped, _Cancelled):
                await self._emit(StepType.system_event, content="Stopped.", status="stopped")
                return self._turn("stopped")
            except _Fatal as exc:
                message = self._redact(str(exc)) or "fatal error"
                await self._emit(StepType.error, content=message, status="fatal", data={"kind": exc.kind, **exc.details})
                return self._turn("error", error={"kind": exc.kind, "message": message, **exc.details})
        finally:
            for call in open_calls(messages):
                await self._remember(messages, not_executed(call))

    def _turn(self, status: TurnStatus, **fields: Any) -> TurnOutcome:
        return TurnOutcome(
            status=status,
            steps=self.turn,
            tool_calls=self._calls,
            tokens_in=self.tokens_in,
            tokens_out=self.tokens_out,
            estimated_cost=round(self._cost(self.tokens_in, self.tokens_out), 8),
            duration_ms=round(max(0.0, self._elapsed()) * 1000, 3),
            **fields,
        )

    async def _remember(self, messages: list[Message], message: Message) -> None:
        if message.role == "assistant" and not message.tool_calls and not (message.content or "").strip():
            return  # an empty reply says nothing, and some providers refuse a history that contains one
        messages.append(message)
        await self._store(message)

    async def _answered(self, reply: Message, messages: list[Message]) -> Any | None:
        return reply  # the episode stays open for the next message

    async def _perform(self, call: ToolCall, messages: list[Message]) -> StepResult | None:
        if self._calls >= self.task.limits.max_tool_calls:
            raise _Truncated(TerminationReason.max_tool_calls)
        self._calls += 1
        return await super()._perform(call, messages)
