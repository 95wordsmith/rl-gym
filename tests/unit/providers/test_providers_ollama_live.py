"""Live tests against a local Ollama server (``@pytest.mark.ollama``).

They talk to a real server and load a real model into memory, so they are **opt-in**: without
``RLGYM_OLLAMA_MODEL`` every one of them is skipped, with the reason shown in the test summary. A test
suite must never decide by itself to load a model: on a server whose default context length is the
model's maximum, even a 2 GB model occupies well over 10 GB.

* ``RLGYM_OLLAMA_MODEL`` - the installed, tool-capable model to use. Required.
* ``RLGYM_OLLAMA_ENDPOINT`` - server to use (default ``http://localhost:11434``).
* ``RLGYM_OLLAMA_NUM_CTX`` - context length requested from the server (default 4096). Sent as ``num_ctx``
  with every request of the native API, which keeps the memory the model needs small and predictable.
* ``RLGYM_OLLAMA_OPENAI_COMPAT=1`` - also run the ``/v1`` round trip. That API cannot carry a context
  length, so the server's own default applies; switch it on only if that default is acceptable.
* ``RLGYM_OLLAMA_THINKING_MODEL`` - also run the reasoning round trip with this thinking-capable model.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

import httpx
import pytest
from providers_support import PARIS_RESULT, WEATHER_TOOL, opening
from rlgym_core import Message, ModelConfig, ModelResponse, SamplingParams
from rlgym_providers import OllamaAdapter, OpenAIChatAdapter, ReActAdapter, create_adapter, resolve_adapter
from rlgym_providers.react import STOP_SEQUENCE

pytestmark = pytest.mark.ollama

ENDPOINT = os.environ.get("RLGYM_OLLAMA_ENDPOINT", "http://localhost:11434").rstrip("/")
#: Requested with every native request, so a run never depends on (or inherits) the server's default.
NUM_CTX = int(os.environ.get("RLGYM_OLLAMA_NUM_CTX", "4096"))
#: Generous: the first request may have to load the model into memory.
TIMEOUT_SECONDS = 240.0
MAX_TURNS = 6


@dataclass(frozen=True)
class LiveOllama:
    endpoint: str
    model: str
    installed: tuple[str, ...]


class RecordingTransport(httpx.AsyncBaseTransport):
    """The real network transport, remembering the JSON bodies that went over the wire."""

    def __init__(self) -> None:
        self._inner = httpx.AsyncHTTPTransport()
        self.bodies: list[dict] = []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if request.content:
            self.bodies.append(json.loads(request.content))
        return await self._inner.handle_async_request(request)

    async def aclose(self) -> None:
        await self._inner.aclose()


def _has_capability(client: httpx.Client, model: str, capability: str) -> bool:
    response = client.post("/api/show", json={"model": model})
    return response.status_code == 200 and capability in (response.json().get("capabilities") or [])


@pytest.fixture(scope="module")
def live() -> LiveOllama:
    """The server and the model named by ``RLGYM_OLLAMA_MODEL``, or a skip that says what is missing."""
    wanted = os.environ.get("RLGYM_OLLAMA_MODEL")
    if not wanted:
        pytest.skip("live Ollama tests load a model into memory: set RLGYM_OLLAMA_MODEL=<installed tool-capable model> to run them")
    try:
        with httpx.Client(base_url=ENDPOINT, timeout=10.0) as client:
            entries = client.get("/api/tags").raise_for_status().json().get("models") or []
            installed = [entry["name"] for entry in sorted(entries, key=lambda entry: entry.get("size") or 0)]
            if _has_capability(client, wanted, "tools"):
                return LiveOllama(endpoint=ENDPOINT, model=wanted, installed=tuple(installed))
    except (httpx.HTTPError, ValueError) as exc:
        pytest.skip(f"no Ollama server reachable at {ENDPOINT} ({type(exc).__name__})")
    pytest.skip(f"RLGYM_OLLAMA_MODEL={wanted} is not installed at {ENDPOINT} or does not support tool calling")


def ollama_config(live: LiveOllama, model: str | None = None, **overrides) -> ModelConfig:
    values = {
        "id": "live-ollama",
        "display_name": "live Ollama model",
        "provider": "ollama",
        "model_identifier": model or live.model,
        "endpoint": live.endpoint,
        "timeout_seconds": TIMEOUT_SECONDS,
        "context_window": NUM_CTX,
        **overrides,
    }
    return ModelConfig(**values)


def params(**extra) -> SamplingParams:
    return SamplingParams(temperature=0.0, max_output_tokens=400, seed=7, timeout_seconds=TIMEOUT_SECONDS, extra=extra)


async def run_tool_loop(adapter, sampling: SamplingParams) -> tuple[list[ModelResponse], list[Message]]:
    """What the agent loop does: execute tool calls, feed protocol errors back, stop at a text answer."""
    messages = opening()
    responses: list[ModelResponse] = []
    for _ in range(MAX_TURNS):
        response = await adapter.generate(messages, [WEATHER_TOOL], sampling)
        responses.append(response)
        messages.append(response.message)
        if response.protocol_error:
            error = {"ok": False, "error": {"code": "PARSE_ERROR", "message": response.protocol_error, "details": {}}}
            messages.append(Message(role="user", content=json.dumps(error)))
            continue
        if not response.message.tool_calls:
            break
        for call in response.message.tool_calls:
            messages.append(Message(role="tool", tool_call_id=call.id, name=call.name, content=PARIS_RESULT))
    return responses, messages


def assert_weather_call(response: ModelResponse) -> None:
    assert response.message.tool_calls, f"the model did not call the tool: {response.message.content!r}"
    call = response.message.tool_calls[0]
    assert call.name == "get_weather" and call.parse_error is None
    assert "paris" in str(call.arguments.get("city", "")).lower()


# ---------------------------------------------------------------------- the four required checks
async def test_live_list_models(live: LiveOllama) -> None:
    adapter = create_adapter(ollama_config(live, "-", timeout_seconds=10))
    try:
        models = await adapter.list_models()
    finally:
        await adapter.aclose()

    names = [model["name"] for model in models]
    assert live.model in names and names == sorted(names)
    assert all(isinstance(model["size"], int) and model["size"] > 0 for model in models)
    # The platform returns this list from a JSON API.
    assert json.loads(json.dumps(models)) == models


async def test_live_test_connection(live: LiveOllama) -> None:
    adapter = create_adapter(ollama_config(live))
    missing = create_adapter(ollama_config(live, "rlgym-no-such-model:latest"))
    try:
        status = await adapter.test_connection()
        missing_status = await missing.test_connection()
    finally:
        await adapter.aclose()
        await missing.aclose()

    assert status.ok is True, status.message
    assert status.native_tool_calling is True, status.message
    assert status.latency_ms is not None and status.latency_ms > 0
    assert status.resolved_model
    assert "tools" in status.details["capabilities"]
    assert status.details["usage"]["reported"] is True

    assert missing_status.ok is False
    assert "ollama pull rlgym-no-such-model:latest" in missing_status.message


async def test_live_native_tool_call_round_trip(live: LiveOllama) -> None:
    transport = RecordingTransport()
    adapter = await resolve_adapter(ollama_config(live, tool_mode="auto"), transport=transport)
    try:
        assert isinstance(adapter, OllamaAdapter) and adapter.effective_tool_mode == "native"
        responses, messages = await run_tool_loop(adapter, params())
    finally:
        await adapter.aclose()

    first, last = responses[0], responses[-1]
    assert_weather_call(first)
    assert first.usage.reported is True and first.usage.tokens_in > 0 and first.usage.tokens_out > 0
    assert first.resolved_model and first.latency_ms > 0
    # The tool result went back in Ollama's native form and the model answered from it.
    chat_bodies = [body for body in transport.bodies if "messages" in body]
    assert chat_bodies[0]["tools"][0]["function"]["name"] == "get_weather"
    tool_message = next(message for message in chat_bodies[1]["messages"] if message["role"] == "tool")
    assert tool_message == {"role": "tool", "content": PARIS_RESULT, "tool_name": "get_weather", "tool_call_id": first.message.tool_calls[0].id}
    assert last.message.tool_calls == [] and last.message.content, f"no text answer within {MAX_TURNS} turns"
    assert "18" in last.message.content or "sunny" in last.message.content.lower()


async def test_live_react_round_trip(live: LiveOllama) -> None:
    transport = RecordingTransport()
    adapter = await resolve_adapter(ollama_config(live, tool_mode="react"), transport=transport)
    try:
        assert isinstance(adapter, ReActAdapter) and adapter.effective_tool_mode == "react"
        responses, messages = await run_tool_loop(adapter, params())
    finally:
        await adapter.aclose()

    # Over the wire the model only ever saw text: no native tool definitions, no tool-role messages.
    assert transport.bodies and all("tools" not in body for body in transport.bodies)
    assert all(message["role"] != "tool" and "tool_calls" not in message for body in transport.bodies for message in body["messages"])
    assert all(body["options"]["stop"] == [STOP_SEQUENCE] for body in transport.bodies)
    assert "# Tool protocol" in transport.bodies[0]["messages"][0]["content"]

    called = [response for response in responses if response.message.tool_calls]
    assert called, f"no reply followed the ReAct protocol: {[response.protocol_error for response in responses]}"
    assert_weather_call(called[0])
    assert called[0].message.tool_calls[0].id.startswith("call_")
    # The observation was sent back as text and the model finished with a Final Answer.
    assert any((message["content"] or "").startswith("Observation: ") for message in transport.bodies[-1]["messages"])
    last = responses[-1]
    assert last.protocol_error is None and last.message.tool_calls == [] and last.message.content, (
        f"no Final Answer within {MAX_TURNS} turns: {[response.protocol_error for response in responses]}"
    )


# ---------------------------------------------------------------------- additional live checks
async def test_live_openai_compatible_endpoint_round_trip(live: LiveOllama) -> None:
    """Ollama's ``/v1`` API is the only OpenAI-format server available without an API key."""
    if os.environ.get("RLGYM_OLLAMA_OPENAI_COMPAT") != "1":
        pytest.skip("the /v1 API cannot carry a context length (the server's default applies): set RLGYM_OLLAMA_OPENAI_COMPAT=1 to run it")
    transport = RecordingTransport()
    config = ollama_config(live, provider="openai_compatible", endpoint=f"{live.endpoint}/v1", tool_mode="auto")
    adapter = await resolve_adapter(config, transport=transport)
    try:
        # "auto" sent one tiny request with a tool definition and the server accepted it.
        assert isinstance(adapter, OpenAIChatAdapter) and adapter.effective_tool_mode == "native"
        responses, messages = await run_tool_loop(adapter, params())
    finally:
        await adapter.aclose()

    first, last = responses[0], responses[-1]
    assert_weather_call(first)
    assert first.usage.reported is True and first.provider_response_id and first.resolved_model
    assert last.message.tool_calls == [] and last.message.content
    echoed = transport.bodies[2]["messages"][2]
    assert echoed["role"] == "assistant" and echoed["tool_calls"][0]["id"] == first.message.tool_calls[0].id
    assert adapter.ignored_params == {}


async def test_live_thinking_round_trip(live: LiveOllama) -> None:
    model = os.environ.get("RLGYM_OLLAMA_THINKING_MODEL")
    if not model:
        pytest.skip("set RLGYM_OLLAMA_THINKING_MODEL=<thinking-capable model> to run the reasoning round trip")
    with httpx.Client(base_url=live.endpoint, timeout=10.0) as client:
        if not (_has_capability(client, model, "thinking") and _has_capability(client, model, "tools")):
            pytest.skip(f"{model} is not installed or lacks the 'thinking' and 'tools' capabilities")

    transport = RecordingTransport()
    adapter = await resolve_adapter(ollama_config(live, model, tool_mode="native"), transport=transport)
    try:
        responses, messages = await run_tool_loop(adapter, params(think=True))
        capabilities = await adapter.model_info()
    finally:
        await adapter.aclose()

    first = responses[0]
    assert_weather_call(first)
    assert capabilities.supports_thinking is True
    # message.thinking is returned by the server and copied verbatim, never invented.
    assert first.message.reasoning_summary and first.message.reasoning_summary.strip()
    # The follow-up request carried the thinking text back and the server accepted it.
    echoed = transport.bodies[1]["messages"][2]
    assert echoed["thinking"] == first.message.reasoning_summary and echoed["tool_calls"]
    assert responses[-1].message.content and responses[-1].message.tool_calls == []
