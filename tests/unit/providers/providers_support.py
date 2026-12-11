"""Shared helpers for the provider adapter tests (no network: everything goes through MockTransport)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
from rlgym_core import Message, ModelConfig, SamplingParams, ToolCall
from rlgym_core.tools import ToolSpec

FIXTURES = Path(__file__).resolve().parent / "fixtures"
#: A fake key that is long and distinctive enough to detect in any leaked message.
API_KEY = "sk-test-0123456789abcdefSECRET"

WEATHER_TOOL = ToolSpec(
    name="get_weather",
    description="Get the current weather for a city.",
    input_schema={
        "type": "object",
        "properties": {"city": {"type": "string", "description": "City name"}},
        "required": ["city"],
        "additionalProperties": False,
    },
)
PARIS_RESULT = '{"ok": true, "data": {"city": "Paris", "temp_c": 18, "conditions": "sunny"}}'
TOKYO_RESULT = '{"ok": true, "data": {"city": "Tokyo", "temp_c": 24, "conditions": "cloudy"}}'
SYSTEM = "You are a weather assistant."
QUESTION = "Compare the weather in Paris and Tokyo."
FOLLOW_UP = "Which city is warmer?"
ASSISTANT_TEXT = "I'll look both up."


def fixture(provider: str, name: str) -> Any:
    """A recorded (or documentation-derived) payload; see ``fixtures/README.md`` for its provenance."""
    return json.loads((FIXTURES / provider / f"{name}.json").read_text(encoding="utf-8"))


def model_config(provider: str, model: str = "test-model", **overrides: Any) -> ModelConfig:
    values: dict[str, Any] = {"display_name": "Test model", "provider": provider, "model_identifier": model}
    if provider in ("openai", "anthropic", "gemini"):
        values["api_key"] = API_KEY
    if provider == "openai_compatible":
        values["endpoint"] = "http://compat.test/v1"
    values.update(overrides)
    return ModelConfig(**values)


def sampling(**overrides: Any) -> SamplingParams:
    values: dict[str, Any] = {"temperature": 0.2, "max_output_tokens": 512, "seed": 7, "timeout_seconds": 30}
    values.update(overrides)
    return SamplingParams(**values)


def conversation(first_id: str = "call_a", second_id: str = "call_b") -> list[Message]:
    """system + user + assistant with two tool calls + both tool results + a follow-up user message."""
    return [
        Message(role="system", content=SYSTEM),
        Message(role="user", content=QUESTION),
        Message(
            role="assistant",
            content=ASSISTANT_TEXT,
            tool_calls=[
                ToolCall(id=first_id, name="get_weather", arguments={"city": "Paris"}),
                ToolCall(id=second_id, name="get_weather", arguments={"city": "Tokyo"}),
            ],
        ),
        Message(role="tool", tool_call_id=first_id, name="get_weather", content=PARIS_RESULT),
        Message(role="tool", tool_call_id=second_id, name="get_weather", content=TOKYO_RESULT),
        Message(role="user", content=FOLLOW_UP),
    ]


def opening() -> list[Message]:
    return [Message(role="system", content=SYSTEM), Message(role="user", content="What is the weather in Paris right now?")]


class Recorder:
    """Handler for ``httpx.MockTransport``: replays queued replies in order and records every request.

    A reply is a JSON body (HTTP 200), a ``(status, body)`` tuple, an exception to raise, or a
    callable ``request -> httpx.Response``. A request without a queued reply fails the test.
    """

    def __init__(self, *replies: Any) -> None:
        self.requests: list[httpx.Request] = []
        self._replies = list(replies)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if not self._replies:
            raise AssertionError(f"unexpected request: {request.method} {request.url}")
        reply = self._replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        if callable(reply):
            return reply(request)
        status, body = reply if isinstance(reply, tuple) else (200, reply)
        if isinstance(body, str):
            return httpx.Response(status, text=body)
        return httpx.Response(status, json=body)

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self)

    def body(self, index: int = -1) -> Any:
        return json.loads(self.requests[index].content)

    def paths(self) -> list[str]:
        return [request.url.path for request in self.requests]
