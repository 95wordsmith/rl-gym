"""Agent execution engine (spec §7): the chat-style loop built *on top of* the episode interface.

The runner knows nothing about databases, queues or HTTP: it talks to an ``Environment`` (reset /
step / truncate / abort), a ``ModelAdapter``, an ``EventSink`` (persist + stream) and a
``RunControl`` (pause / stop / cancel).
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any, Protocol

from rlgym_core import (
    FinalAnswerAction,
    Message,
    ModelConfig,
    ModelResponse,
    RunOutcome,
    SamplingParams,
    StepResult,
    StepType,
    TaskDefinition,
    TerminationReason,
    ToolCall,
    ToolCallAction,
    TrajectoryStep,
    utcnow,
)
from rlgym_core.tools import SUBMIT_FINAL_ANSWER_TOOL, ToolSpec
from rlgym_envruntime import Environment
from rlgym_providers import ModelAdapter, ModelError, TransientModelError

from .prompts import assemble_system_message, episode_config_for

logger = logging.getLogger("rlgym.agent")


class ControlSignal(str, Enum):
    none = "none"
    pause = "pause"
    stop = "stop"
    cancel = "cancel"


class RunControl(Protocol):
    async def poll(self) -> ControlSignal: ...


class NullControl:
    async def poll(self) -> ControlSignal:
        return ControlSignal.none


class EventSink(Protocol):
    async def emit(self, step: TrajectoryStep) -> TrajectoryStep: ...


class MemorySink:
    """Collects events in memory (tests, oracle validation)."""

    def __init__(self) -> None:
        self.steps: list[TrajectoryStep] = []

    async def emit(self, step: TrajectoryStep) -> TrajectoryStep:
        step.seq = len(self.steps) + 1
        self.steps.append(step)
        return step


class _Cancelled(Exception):
    pass


class _Stopped(Exception):
    pass


class _Truncated(Exception):
    def __init__(self, reason: TerminationReason) -> None:
        self.reason = reason
        super().__init__(reason.value)


class _Fatal(Exception):
    def __init__(self, message: str, *, kind: str = "model_error", details: dict[str, Any] | None = None) -> None:
        self.kind = kind
        self.details = details or {}
        super().__init__(message)


@dataclass
class PreparedEpisode:
    system_message: str
    user_prompt: str
    tool_specs: list[ToolSpec]
    initial_state_hash: str | None
    principal: dict[str, Any]
    environment: dict[str, Any]


NO_TOOL_CALL_REMINDER = (
    "No tool call was received. Keep working with the tools, or call "
    f"`{SUBMIT_FINAL_ANSWER_TOOL}` once the task is fully complete."
)


class EpisodeRunner:
    def __init__(
        self,
        *,
        env: Environment,
        adapter: ModelAdapter,
        task: TaskDefinition,
        model: ModelConfig,
        sink: EventSink,
        control: RunControl | None = None,
        validate_outputs: bool = False,
        step_diff: bool = True,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        monotonic: Callable[[], float] = time.monotonic,
        control_poll_seconds: float = 0.5,
    ) -> None:
        self.env = env
        self.adapter = adapter
        self.task = task
        self.model = model
        self.sink = sink
        self.control = control or NullControl()
        self.validate_outputs = validate_outputs
        self.step_diff = step_diff
        self._sleep = sleep
        self._monotonic = monotonic
        self._poll = control_poll_seconds

        self.prepared: PreparedEpisode | None = None
        self.evaluation_report: dict[str, Any] | None = None
        self.resolved_model: str | None = None
        self.turn = 0
        self.tokens_in = 0
        self.tokens_out = 0
        self.parse_errors = 0
        self.model_retries = 0
        self._started = 0.0
        self._paused_total = 0.0
        self._final_answer: str | None = None

    # ------------------------------------------------------------------ helpers
    def _redact(self, text: str | None) -> str | None:
        key = self.model.api_key
        if text and key and len(key) >= 6:
            return text.replace(key, "***")
        return text

    async def _emit(self, step_type: StepType, **fields: Any) -> TrajectoryStep:
        if "content" in fields:
            fields["content"] = self._redact(fields["content"])
        step = TrajectoryStep(step=self.turn, timestamp=utcnow(), type=step_type, **fields)
        return await self.sink.emit(step)

    def _elapsed(self) -> float:
        return self._monotonic() - self._started - self._paused_total

    def _cost(self, tokens_in: int, tokens_out: int) -> float:
        return self.model.pricing.cost(tokens_in, tokens_out)

    async def _checkpoint(self) -> None:
        """Honour pause / stop / cancel between steps."""
        signal = await self.control.poll()
        if signal == ControlSignal.pause:
            paused_at = self._monotonic()
            await self._emit(StepType.system_event, content="Run paused.", status="paused")
            while signal == ControlSignal.pause:
                await self._sleep(self._poll)
                signal = await self.control.poll()
            self._paused_total += self._monotonic() - paused_at
            if signal == ControlSignal.none:
                await self._emit(StepType.system_event, content="Run resumed.", status="resumed")
        if signal == ControlSignal.cancel:
            raise _Cancelled()
        if signal == ControlSignal.stop:
            raise _Stopped()

    async def _await_cancellable(self, awaitable: Awaitable[Any], timeout: float) -> Any:
        """Await a model call while watching for cancellation and the episode time limit."""
        task = asyncio.ensure_future(awaitable)
        deadline = self._monotonic() + timeout
        try:
            while True:
                done, _ = await asyncio.wait({task}, timeout=self._poll)
                if task in done:
                    return task.result()
                if await self.control.poll() == ControlSignal.cancel:
                    raise _Cancelled()
                if self._monotonic() >= deadline:
                    raise _Truncated(TerminationReason.timeout)
        finally:
            if not task.done():
                task.cancel()
                try:
                    await task
                except (asyncio.CancelledError, Exception):  # noqa: BLE001
                    pass

    def _backoff(self, attempt: int) -> float:
        policy = self.task.retry_policy
        if policy.backoff == "none":
            return 0.0
        if policy.backoff == "fixed":
            return policy.base_delay_seconds
        return min(policy.max_delay_seconds, policy.base_delay_seconds * (2 ** (attempt - 1)))

    async def _generate(self, messages: list[Message]) -> ModelResponse:
        limits = self.task.limits
        policy = self.task.retry_policy
        attempt = 0
        while True:
            remaining = limits.max_seconds - self._elapsed()
            if remaining <= 0:
                raise _Truncated(TerminationReason.timeout)
            temperature = self.task.sampling.temperature
            params = SamplingParams(
                temperature=self.model.temperature if temperature is None else temperature,
                max_output_tokens=self.task.sampling.max_output_tokens or self.model.max_output_tokens,
                seed=self.task.episode.seed,
                timeout_seconds=max(1.0, min(self.model.timeout_seconds, remaining)),
                extra=dict(self.model.extra_params),
            )
            assert self.prepared is not None
            try:
                return await self._await_cancellable(
                    self.adapter.generate(messages, self.prepared.tool_specs, params), timeout=remaining
                )
            except TransientModelError as exc:
                attempt += 1
                if attempt > policy.model_retries:
                    raise _Fatal(
                        f"Model call failed after {attempt} attempt(s): {exc}",
                        details={"status_code": exc.status_code, "attempts": attempt},
                    ) from exc
                self.model_retries += 1
                delay = self._backoff(attempt)
                await self._emit(
                    StepType.error,
                    content=f"Transient model error (attempt {attempt} of {policy.model_retries + 1}): {exc}. Retrying in {delay:g}s.",
                    status="retrying",
                    data={"status_code": exc.status_code, "attempt": attempt, "retry_in_seconds": delay},
                )
                waited = 0.0
                while waited < delay:
                    if await self.control.poll() == ControlSignal.cancel:
                        raise _Cancelled() from None
                    chunk = min(self._poll, delay - waited)
                    await self._sleep(chunk)
                    waited += chunk
            except ModelError as exc:
                raise _Fatal(f"Model call failed: {exc}", details={"status_code": exc.status_code}) from exc

    # ------------------------------------------------------------------ prepare
    async def prepare(self) -> PreparedEpisode:
        """Reset the environment and assemble the instructions exactly as the model will see them."""
        config = episode_config_for(self.task, validate_outputs=self.validate_outputs)
        config.step_diff = self.step_diff
        observation = await asyncio.to_thread(
            self.env.reset, seed=self.task.episode.seed, initial_state=self.task.initial_state, episode_config=config
        )
        info = (observation.data or {}).get("environment", {})
        system_message = assemble_system_message(
            self.task.system_message,
            manifest=self.env.package.manifest,
            instructions=self.env.package.instructions,
            principal=info.get("principal", {}),
            current_time=info.get("current_time", ""),
            writes_allowed=self.task.tool_policy.allow_writes,
            submit_tool_enabled=config.enable_submit_tool,
        )
        self.prepared = PreparedEpisode(
            system_message=system_message,
            user_prompt=self.task.user_prompt,
            tool_specs=self.env.tool_specs(),
            initial_state_hash=self.env.status.initial_snapshot_hash,
            principal=info.get("principal", {}),
            environment=info,
        )
        return self.prepared

    # ------------------------------------------------------------------ run
    async def run(self) -> RunOutcome:
        if self.prepared is None:
            await self.prepare()
        assert self.prepared is not None
        self._started = self._monotonic()
        limits = self.task.limits
        await self._emit(
            StepType.system_event,
            content="Episode started.",
            status="started",
            env_time=self.env.clock().now(),
            data={
                "gym": self.env.package.ref,
                "model": self.model.label,
                "is_scripted": self.model.is_scripted,
                "principal": self.prepared.principal,
                "tools": [spec.name for spec in self.prepared.tool_specs],
                "limits": limits.model_dump(),
                "initial_state_hash": self.prepared.initial_state_hash,
                "seed": self.task.episode.seed,
            },
        )
        messages: list[Message] = [
            Message(role="system", content=self.prepared.system_message),
            Message(role="user", content=self.prepared.user_prompt),
        ]
        try:
            final = await self._loop(messages)
            return await self._finish(final, None)
        except _Truncated as exc:
            await self._emit(StepType.system_event, content=f"Limit reached: {exc.reason.value}.", status="truncated", data={"reason": exc.reason.value})
            final = await asyncio.to_thread(self.env.truncate, exc.reason.value) if self.env.is_active else None
            return await self._finish(final, exc.reason)
        except _Stopped:
            await self._emit(StepType.system_event, content="Stop requested: ending the episode and evaluating the current state.", status="stopped")
            final = await asyncio.to_thread(self.env.truncate, TerminationReason.stopped.value) if self.env.is_active else None
            return await self._finish(final, TerminationReason.stopped)
        except _Cancelled:
            await self._emit(StepType.system_event, content="Run cancelled. No evaluation is performed.", status="cancelled")
            if self.env.is_active:
                await asyncio.to_thread(self.env.abort, TerminationReason.cancelled.value)
            return self._outcome(TerminationReason.cancelled, None)
        except _Fatal as exc:
            message = self._redact(str(exc)) or "fatal error"
            await self._emit(StepType.error, content=message, status="fatal", data={"kind": exc.kind, **exc.details})
            if self.env.is_active:
                await asyncio.to_thread(self.env.abort, TerminationReason.error.value)
            return self._outcome(TerminationReason.error, None, error={"kind": exc.kind, "message": message, **exc.details})

    async def _loop(self, messages: list[Message]) -> Any:
        limits = self.task.limits
        while True:
            await self._checkpoint()
            if self.turn >= limits.max_steps:
                raise _Truncated(TerminationReason.max_steps)
            if self._elapsed() >= limits.max_seconds:
                raise _Truncated(TerminationReason.timeout)
            if self.tokens_in + self.tokens_out >= limits.max_tokens:
                raise _Truncated(TerminationReason.token_limit)

            self.turn += 1
            response = await self._generate(messages)
            usage = response.usage
            self.tokens_in += usage.tokens_in
            self.tokens_out += usage.tokens_out
            if response.resolved_model:
                self.resolved_model = response.resolved_model
            reply = response.message
            await self._emit(
                StepType.agent_message,
                content=reply.content,
                reasoning_summary=reply.reasoning_summary,
                duration_ms=response.latency_ms,
                tokens_in=usage.tokens_in,
                tokens_out=usage.tokens_out,
                provider_response_id=response.provider_response_id,
                status=response.finish_reason,
                data={
                    "tool_calls": [{"id": c.id, "name": c.name, "arguments": c.arguments} for c in reply.tool_calls],
                    "usage_reported": usage.reported,
                    "estimated_cost": self._cost(usage.tokens_in, usage.tokens_out),
                    "resolved_model": response.resolved_model,
                },
            )
            await self._remember(messages, reply)

            if response.protocol_error:
                self.parse_errors += 1
                error = {"ok": False, "error": {"code": "PARSE_ERROR", "message": response.protocol_error, "details": {}}}
                await self._emit(StepType.error, content=response.protocol_error, status="parse_error", result=error)
                await self._remember(messages, Message(role="user", content=json.dumps(error)))
                continue

            if not reply.tool_calls:
                final = await self._answered(reply, messages)
                if final is not None:
                    return final
                continue

            for call in reply.tool_calls:
                final = await self._perform(call, messages)
                if final is not None:
                    return final

    async def _remember(self, messages: list[Message], message: Message) -> None:
        """Add a message to the history the model sees next."""
        messages.append(message)

    async def _answered(self, reply: Message, messages: list[Message]) -> Any | None:
        """The model replied without a tool call. Returns the end of the episode, or ``None`` to go on."""
        if self.task.stop_on_completion:
            self._final_answer = reply.content or ""
            return await asyncio.to_thread(self.env.step, FinalAnswerAction(type="final_answer", content=self._final_answer))
        await self._remember(messages, Message(role="user", content=NO_TOOL_CALL_REMINDER))
        return None

    async def _perform(self, call: ToolCall, messages: list[Message]) -> StepResult | None:
        """Carry out one tool call. Returns a result only when the environment ended the episode."""
        action = ToolCallAction(tool_name=call.name, arguments=call.arguments, call_id=call.id, argument_error=call.parse_error)
        await self._emit(StepType.tool_call, tool_name=call.name, tool_call_id=call.id, arguments=call.arguments)
        result: StepResult = await asyncio.to_thread(self.env.step, action)
        if result.terminated or result.truncated:
            if result.terminated:
                self._final_answer = (result.observation.data or {}).get("final_answer")
            else:
                await self._emit(
                    StepType.system_event,
                    content=f"Limit reached: {result.info.termination_reason}.",
                    status="truncated",
                    data={"reason": result.info.termination_reason},
                )
            return result
        info = result.info
        await self._emit(
            StepType.tool_result,
            tool_name=call.name,
            tool_call_id=call.id,
            result=result.observation.data,
            content=result.observation.text,
            status=info.tool_status,
            duration_ms=info.duration_ms,
            reward_shaping_delta=info.shaping_delta,
            env_time=info.env_time,
            data={
                "error_code": info.error_code,
                "state_diff": info.state_diff.model_dump() if info.state_diff else None,
                "step_changes": info.step_changes.model_dump() if info.step_changes else None,
                "events": info.events,
                "gym_bugs": info.gym_bugs,
                "tool_calls_used": info.tool_calls_used,
            },
        )
        await self._remember(messages, Message(role="tool", tool_call_id=call.id, name=call.name, content=result.observation.text))
        if await self.control.poll() == ControlSignal.cancel:
            raise _Cancelled()
        return None

    # ------------------------------------------------------------------ outcome
    async def _finish(self, final: StepResult | None, forced_reason: TerminationReason | None) -> RunOutcome:
        reason = forced_reason
        if reason is None:
            raw = final.info.termination_reason if final is not None else None
            reason = TerminationReason(raw) if raw in TerminationReason._value2member_map_ else TerminationReason.final_answer
        outcome = self._outcome(reason, final)
        evaluation = final.info.evaluation if final is not None else None
        if evaluation is not None:
            evaluation = dict(evaluation)
            evaluation.update(
                tokens_in=self.tokens_in,
                tokens_out=self.tokens_out,
                estimated_cost=outcome.estimated_cost,
                duration_ms=outcome.duration_ms,
                tool_call_count=outcome.tool_calls,
            )
            self.evaluation_report = evaluation
            failed = [v["id"] for v in evaluation.get("verifier_results", []) if not v.get("passed")]
            await self._emit(
                StepType.system_event,
                content=(
                    f"Evaluation complete: {'success' if evaluation.get('success') else 'failure'} "
                    f"(terminal reward {evaluation.get('terminal_reward'):.3f})."
                ),
                status="evaluated",
                data={
                    "success": evaluation.get("success"),
                    "terminal_reward": evaluation.get("terminal_reward"),
                    "shaped_reward": evaluation.get("shaped_reward"),
                    "failed_verifiers": failed,
                    "has_verifier_errors": evaluation.get("has_verifier_errors"),
                },
            )
        await self._emit(
            StepType.system_event,
            content=f"Episode finished: {reason.value}.",
            status="finished",
            data={"termination_reason": reason.value, "state_diff": outcome.state_diff_summary.model_dump() if outcome.state_diff_summary else None},
        )
        return outcome

    def _outcome(self, reason: TerminationReason, final: StepResult | None, error: dict[str, Any] | None = None) -> RunOutcome:
        evaluation = final.info.evaluation if final is not None else None
        status = None
        try:
            status = self.env.status
        except Exception:  # noqa: BLE001 - environment may never have been reset
            status = None
        fields: dict[str, Any] = dict(
            termination_reason=reason,
            final_answer=self._final_answer,
            steps=self.turn,
            tool_calls=status.tool_calls if status else 0,
            tokens_in=self.tokens_in,
            tokens_out=self.tokens_out,
            estimated_cost=round(self._cost(self.tokens_in, self.tokens_out), 8),
            duration_ms=round(max(0.0, self._elapsed()) * 1000, 3) if self._started else 0.0,
            parse_errors=self.parse_errors,
            model_retries=self.model_retries,
            per_step_shaping=list(status.per_step_shaping) if status else [],
            initial_state_hash=status.initial_snapshot_hash if status else None,
            final_state_hash=status.final_snapshot_hash if status else None,
            state_diff_summary=final.info.state_diff if final is not None else None,
            error=error,
        )
        if evaluation is not None:
            fields.update(
                evaluated=True,
                terminal_reward=evaluation.get("terminal_reward"),
                shaped_reward=evaluation.get("shaped_reward"),
                success=evaluation.get("success"),
                verifier_results=evaluation.get("verifier_results", []),
            )
        return RunOutcome.model_validate(fields)
