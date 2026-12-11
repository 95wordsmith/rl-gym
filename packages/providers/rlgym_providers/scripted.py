"""Scripted provider — **testing only** (spec §6).

Replays a fixed list of actions (typically a task's oracle solution) so the agent loop, verifiers and
isolation can be exercised deterministically without an LLM. It is never a real model: runs made
with it are flagged ``is_scripted`` and excluded from analytics by default.
"""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from rlgym_core import (
    Capabilities,
    ConnectionStatus,
    Message,
    ModelConfig,
    ModelResponse,
    SamplingParams,
    ToolCall,
    Usage,
)
from rlgym_core.matching import get_path
from rlgym_core.tools import SUBMIT_FINAL_ANSWER_TOOL, ToolSpec

from .base import FatalModelError

_REF = re.compile(r"\$\{steps\.(\d+)\.([^}]+)\}")
_MISSING = object()
DEFAULT_FINAL_ANSWER = "Scripted action sequence complete."


def resolve_references(value: Any, results: list[dict[str, Any]]) -> Any:
    """Replace ``${steps.N.path}`` with a value from the N-th earlier tool result (0-based).

    A string that is exactly one reference keeps the referenced value's type; references embedded in
    a longer string are interpolated as text.
    """

    def lookup(match: re.Match[str]) -> Any:
        index = int(match.group(1))
        if index >= len(results):
            raise FatalModelError(f"scripted reference {match.group(0)} points at a step that has not run yet")
        found = get_path(results[index], match.group(2), _MISSING)
        if found is _MISSING:
            raise FatalModelError(f"scripted reference {match.group(0)} did not resolve against the tool result")
        return found

    if isinstance(value, str):
        whole = _REF.fullmatch(value)
        if whole:
            return lookup(whole)
        return _REF.sub(lambda m: str(lookup(m)), value)
    if isinstance(value, list):
        return [resolve_references(item, results) for item in value]
    if isinstance(value, dict):
        return {key: resolve_references(item, results) for key, item in value.items()}
    return value


class ScriptedAdapter:
    """One scripted action per turn, then a final answer. The cursor is derived from the transcript."""

    def __init__(self, config: ModelConfig, script: list[dict[str, Any]], *, final_answer: str | None = None) -> None:
        self.config = config
        self.script = [dict(step) for step in script]
        self.final_answer = final_answer or DEFAULT_FINAL_ANSWER
        # Optional pause before each scripted turn (``extra_params.step_delay_seconds``, at most 5 s), so
        # live monitoring and pause / stop / cancel can be exercised without a model.
        try:
            delay = float((config.extra_params or {}).get("step_delay_seconds") or 0.0)
        except (TypeError, ValueError):
            delay = 0.0
        self.step_delay_seconds = min(max(delay, 0.0), 5.0)

    def capabilities(self) -> Capabilities:
        return Capabilities(native_tool_calling=True, parallel_tool_calls=False, max_context=None, reasoning_summaries=False)

    async def test_connection(self) -> ConnectionStatus:
        return ConnectionStatus(
            ok=True,
            latency_ms=0.0,
            message="Scripted provider (testing only): replays a fixed action list; no model is called.",
            native_tool_calling=True,
        )

    async def generate(self, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> ModelResponse:
        if self.step_delay_seconds:
            await asyncio.sleep(self.step_delay_seconds)
        cursor = sum(1 for message in messages if message.role == "assistant")
        results: list[dict[str, Any]] = []
        for message in messages:
            if message.role == "tool":
                try:
                    results.append(json.loads(message.content or "{}"))
                except json.JSONDecodeError:
                    results.append({})
        if cursor >= len(self.script):
            if any(tool.name == SUBMIT_FINAL_ANSWER_TOOL for tool in tools):
                # The task requires an explicit submit call (stop_on_completion = false).
                call = ToolCall(id=f"scripted_{cursor}", name=SUBMIT_FINAL_ANSWER_TOOL, arguments={"answer": self.final_answer})
                reply = Message(role="assistant", content=None, tool_calls=[call])
                finish = "tool_calls"
            else:
                reply = Message(role="assistant", content=self.final_answer)
                finish = "stop"
        else:
            step = self.script[cursor]
            arguments = resolve_references(step.get("arguments") or {}, results)
            call = ToolCall(id=f"scripted_{cursor}", name=str(step["tool_name"]), arguments=arguments)
            reply = Message(role="assistant", content=None, tool_calls=[call])
            finish = "tool_calls"
        return ModelResponse(
            message=reply,
            finish_reason=finish,
            usage=Usage(tokens_in=0, tokens_out=0, reported=False),
            provider_response_id=f"scripted-{cursor}",
            resolved_model=self.config.model_identifier,
            latency_ms=0.0,
        )

    async def aclose(self) -> None:
        return None


def scripted_model_config(name: str = "Scripted oracle (testing only)", identifier: str = "oracle") -> ModelConfig:
    return ModelConfig(display_name=name, provider="scripted", model_identifier=identifier)
