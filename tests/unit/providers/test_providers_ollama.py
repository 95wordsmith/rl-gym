"""Ollama adapter: request shape, parsing of live captures, model discovery and capability probing."""

from __future__ import annotations

import httpx
from providers_support import (
    API_KEY,
    ASSISTANT_TEXT,
    FOLLOW_UP,
    PARIS_RESULT,
    QUESTION,
    SYSTEM,
    TOKYO_RESULT,
    WEATHER_TOOL,
    Recorder,
    conversation,
    fixture,
    model_config,
    opening,
    sampling,
)
from rlgym_core import Message, SamplingParams
from rlgym_providers import OllamaAdapter
from rlgym_providers.common import PROBE_TOOL

WIRE_TOOL = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Get the current weather for a city.",
        "parameters": WEATHER_TOOL.input_schema,
    },
}


def adapter_for(recorder: Recorder, model: str = "llama3.2:latest", **overrides) -> OllamaAdapter:
    return OllamaAdapter(model_config("ollama", model, **overrides), transport=recorder.transport)


async def generate(name: str, messages: list[Message] | None = None, model: str = "llama3.2:latest"):
    recorder = Recorder(fixture("ollama", name))
    adapter = adapter_for(recorder, model)
    try:
        return await adapter.generate(messages or opening(), [WEATHER_TOOL], sampling())
    finally:
        await adapter.aclose()


# ---------------------------------------------------------------------- request shape
async def test_request_shape() -> None:
    recorder = Recorder(fixture("ollama", "chat_text"))
    adapter = adapter_for(recorder, context_window=8192)
    await adapter.generate(conversation(), [WEATHER_TOOL], sampling(extra={"think": False, "top_p": 0.9}))
    await adapter.aclose()

    request = recorder.requests[0]
    assert (request.method, str(request.url)) == ("POST", "http://localhost:11434/api/chat")
    assert "authorization" not in request.headers
    assert request.headers["content-type"] == "application/json"
    assert recorder.body() == {
        "model": "llama3.2:latest",
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": QUESTION},
            {
                "role": "assistant",
                "content": ASSISTANT_TEXT,
                "tool_calls": [
                    {"id": "call_a", "type": "function", "function": {"index": 0, "name": "get_weather", "arguments": {"city": "Paris"}}},
                    {"id": "call_b", "type": "function", "function": {"index": 1, "name": "get_weather", "arguments": {"city": "Tokyo"}}},
                ],
            },
            {"role": "tool", "content": PARIS_RESULT, "tool_name": "get_weather", "tool_call_id": "call_a"},
            {"role": "tool", "content": TOKYO_RESULT, "tool_name": "get_weather", "tool_call_id": "call_b"},
            {"role": "user", "content": FOLLOW_UP},
        ],
        "stream": False,
        "tools": [WIRE_TOOL],
        "think": False,
        "options": {"temperature": 0.2, "num_predict": 512, "seed": 7, "num_ctx": 8192, "top_p": 0.9},
    }


async def test_minimal_request_has_no_options_or_tools() -> None:
    recorder = Recorder(fixture("ollama", "chat_text"))
    adapter = adapter_for(recorder)
    await adapter.generate(opening(), [], SamplingParams())
    await adapter.aclose()
    assert set(recorder.body()) == {"model", "messages", "stream"}
    assert recorder.body()["stream"] is False


async def test_extra_options_dict_is_merged_and_fixed_fields_are_protected() -> None:
    recorder = Recorder(fixture("ollama", "chat_text"))
    adapter = adapter_for(recorder)
    extra = {"options": {"top_k": 20, "temperature": 0.7}, "keep_alive": "10m", "stream": True, "model": "other", "format": "json"}
    await adapter.generate(opening(), [], sampling(extra=extra))
    await adapter.aclose()
    body = recorder.body()
    assert body["model"] == "llama3.2:latest" and body["stream"] is False
    assert (body["keep_alive"], body["format"]) == ("10m", "json")
    assert body["options"] == {"temperature": 0.7, "num_predict": 512, "seed": 7, "top_k": 20}


async def test_endpoint_and_api_key_handling() -> None:
    recorder = Recorder(fixture("ollama", "chat_text"))
    adapter = adapter_for(recorder, endpoint="https://ollama.example.test/api/", api_key=API_KEY)
    await adapter.generate(opening(), [], SamplingParams())
    await adapter.aclose()
    assert str(recorder.requests[0].url) == "https://ollama.example.test/api/chat"
    assert recorder.requests[0].headers["authorization"] == f"Bearer {API_KEY}"


async def test_tool_name_falls_back_to_the_call_that_produced_the_id() -> None:
    recorder = Recorder(fixture("ollama", "chat_text"))
    adapter = adapter_for(recorder)
    history = conversation()
    history[3] = Message(role="tool", tool_call_id="call_a", content=PARIS_RESULT)
    await adapter.generate(history, [WEATHER_TOOL], sampling())
    await adapter.aclose()
    assert recorder.body()["messages"][3]["tool_name"] == "get_weather"


# ---------------------------------------------------------------------- parsing live captures
async def test_single_tool_call() -> None:
    response = await generate("chat_single_tool_call")
    message = response.message
    assert message.content is None
    assert [(c.id, c.name, c.arguments, c.parse_error) for c in message.tool_calls] == [
        ("call_85wuevwo", "get_weather", {"city": "Paris"}, None)
    ]
    # Ollama reports "stop" for tool calls too; the value is passed through unchanged.
    assert response.finish_reason == "stop"
    assert (response.usage.tokens_in, response.usage.tokens_out, response.usage.reported) == (176, 13, True)
    assert response.resolved_model == "llama3.2:latest"
    assert response.provider_response_id is None
    assert message.reasoning_summary is None


async def test_parallel_tool_calls() -> None:
    response = await generate("chat_parallel_tool_calls", model="qwen3:14b")
    assert [(c.id, c.arguments) for c in response.message.tool_calls] == [
        ("call_eybjxn4m", {"city": "Paris"}),
        ("call_c1dyekfw", {"city": "Tokyo"}),
    ]
    assert (response.usage.tokens_in, response.usage.tokens_out) == (179, 41)


async def test_plain_text_answers() -> None:
    assert (await generate("chat_text")).message.content == "Pong"
    final = await generate("chat_after_tool_result")
    assert final.message.content == "The current weather in Paris is sunny with a temperature of 18 degrees Celsius."
    assert final.message.tool_calls == []
    assert (final.usage.tokens_in, final.usage.tokens_out) == (132, 17)


async def test_thinking_is_the_reasoning_summary_verbatim_and_is_sent_back() -> None:
    payload = fixture("ollama", "chat_thinking_tool_call")
    recorder = Recorder(payload, fixture("ollama", "chat_after_tool_result"))
    adapter = adapter_for(recorder, "qwen3:14b")
    messages = opening()
    reply = (await adapter.generate(messages, [WEATHER_TOOL], sampling(extra={"think": True}))).message
    assert reply.reasoning_summary == payload["message"]["thinking"]
    assert reply.tool_calls[0].id == "call_me2stpso"

    messages += [reply, Message(role="tool", tool_call_id="call_me2stpso", name="get_weather", content=PARIS_RESULT)]
    await adapter.generate(messages, [WEATHER_TOOL], sampling(extra={"think": True}))
    await adapter.aclose()
    assert recorder.body()["think"] is True
    assert recorder.body()["messages"][2:] == [
        {
            "role": "assistant",
            "content": "",
            "thinking": payload["message"]["thinking"],
            "tool_calls": [
                {"id": "call_me2stpso", "type": "function", "function": {"index": 0, "name": "get_weather", "arguments": {"city": "Paris"}}}
            ],
        },
        {"role": "tool", "content": PARIS_RESULT, "tool_name": "get_weather", "tool_call_id": "call_me2stpso"},
    ]


async def test_malformed_arguments_become_a_parse_error() -> None:
    response = await generate("chat_malformed_arguments")
    (call,) = response.message.tool_calls
    assert (call.id, call.name, call.arguments) == ("call_85wuevwo", "get_weather", {})
    assert call.parse_error is not None and "not valid JSON" in call.parse_error


async def test_missing_tool_call_id_gets_a_stable_generated_id() -> None:
    history = [*opening(), Message(role="assistant", content="earlier turn"), Message(role="user", content="again")]
    response = await generate("chat_tool_call_without_id", history)
    assert [c.id for c in response.message.tool_calls] == ["call_2_0"]


async def test_usage_absent_is_flagged() -> None:
    response = await generate("chat_usage_absent")
    assert (response.usage.tokens_in, response.usage.tokens_out, response.usage.reported) == (0, 0, False)
    assert response.message.content == "Pong"


# ---------------------------------------------------------------------- discovery
async def test_list_models_reads_api_tags() -> None:
    recorder = Recorder(fixture("ollama", "tags"))
    adapter = adapter_for(recorder, "-")
    models = await adapter.list_models()
    await adapter.aclose()

    assert (recorder.requests[0].method, recorder.requests[0].url.path) == ("GET", "/api/tags")
    assert [model["name"] for model in models] == ["llama3.2:latest", "qwen3-coder:30b", "qwen3:14b"]
    assert models[0] == {
        "name": "llama3.2:latest",
        "size": 2019393189,
        "parameter_size": "3.2B",
        "family": "llama",
        "quantization_level": "Q4_K_M",
        "modified_at": "2026-08-17T11:12:10.8124074Z",
        "digest": "a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72",
        "capabilities": ["completion", "tools"],
        "context_length": 131072,
    }
    assert models[2]["capabilities"] == ["completion", "tools", "thinking"]


async def test_list_models_tolerates_odd_entries() -> None:
    payload = {"models": [{"model": "b:latest", "size": 2}, {"size": 3}, "junk", {"name": "a:latest", "details": None}]}
    adapter = adapter_for(Recorder(payload, {"unexpected": True}), "-")
    models = await adapter.list_models()
    assert [model["name"] for model in models] == ["a:latest", "b:latest"]
    assert models[0]["size"] is None and models[0]["family"] is None
    # A server that answers with something else entirely yields an empty list, not an exception.
    assert await adapter.list_models() == []
    await adapter.aclose()


async def test_model_info_is_probed_once_and_cached() -> None:
    recorder = Recorder(fixture("ollama", "show_qwen3_14b"))
    adapter = adapter_for(recorder, "qwen3:14b")
    before = adapter.capabilities()
    info = await adapter.model_info()
    assert await adapter.model_info() is info
    assert await adapter.supports_native_tools() is True
    after = adapter.capabilities()
    await adapter.aclose()

    assert len(recorder.requests) == 1
    assert (recorder.requests[0].url.path, recorder.body(0)) == ("/api/show", {"model": "qwen3:14b"})
    assert info.capabilities == ("completion", "tools", "thinking")
    assert (info.context_length, info.family, info.parameter_size, info.quantization_level) == (40960, "qwen3", "14.8B", "Q4_K_M")
    # Before the probe tool calling is assumed and the context size is unknown.
    assert (before.native_tool_calling, before.max_context, before.reasoning_summaries) == (True, None, False)
    assert (after.native_tool_calling, after.parallel_tool_calls, after.max_context, after.reasoning_summaries) == (True, True, 40960, True)


async def test_configured_context_window_wins_over_the_probed_one() -> None:
    recorder = Recorder(fixture("ollama", "show_llama3.2"))
    adapter = adapter_for(recorder, context_window=8192)
    await adapter.model_info()
    await adapter.aclose()
    assert adapter.capabilities().max_context == 8192


async def test_model_without_tools_capability() -> None:
    recorder = Recorder(fixture("ollama", "show_without_tools"))
    adapter = adapter_for(recorder, "gemma-like")
    assert await adapter.supports_native_tools() is False
    assert await adapter.supports_native_tools() is False
    await adapter.aclose()
    assert len(recorder.requests) == 1
    assert adapter.capabilities().native_tool_calling is False


async def test_legacy_server_without_capability_list_is_probed_with_a_request() -> None:
    recorder = Recorder(
        fixture("ollama", "show_legacy_no_capabilities"),
        (400, fixture("ollama", "error_tools_unsupported")),
        fixture("ollama", "chat_text"),
    )
    adapter = adapter_for(recorder)
    assert await adapter.supports_native_tools() is False
    await adapter.aclose()

    assert recorder.paths() == ["/api/show", "/api/chat", "/api/chat"]
    assert recorder.body(1)["tools"][0]["function"]["name"] == PROBE_TOOL.name
    assert "tools" not in recorder.body(2)


# ---------------------------------------------------------------------- connection test
async def test_connection_with_a_tool_capable_model() -> None:
    recorder = Recorder(fixture("ollama", "show_llama3.2"), fixture("ollama", "chat_single_tool_call"))
    adapter = adapter_for(recorder)
    status = await adapter.test_connection()
    await adapter.aclose()

    assert recorder.paths() == ["/api/show", "/api/chat"]
    probe = recorder.body(1)
    assert probe["tools"][0]["function"]["name"] == PROBE_TOOL.name
    assert probe["options"]["num_predict"] == 512
    assert status.ok is True and status.native_tool_calling is True
    assert status.resolved_model == "llama3.2:latest"
    assert status.latency_ms is not None and status.latency_ms >= 0
    assert "native tool calling works" in status.message
    assert status.details["tool_call_emitted"] is True
    assert status.details["capabilities"] == ["completion", "tools"]
    assert status.details["context_length"] == 131072
    assert status.details["usage"] == {"tokens_in": 176, "tokens_out": 13, "reported": True}


async def test_connection_with_a_model_that_lacks_tool_support_offers_no_tool() -> None:
    recorder = Recorder(fixture("ollama", "show_without_tools"), fixture("ollama", "chat_text"))
    adapter = adapter_for(recorder)
    status = await adapter.test_connection()
    await adapter.aclose()

    assert "tools" not in recorder.body(1)
    assert status.ok is True and status.native_tool_calling is False
    assert status.details["tools_offered"] is False
    assert "ReAct" in status.message


async def test_connection_reports_a_missing_model_with_a_pull_hint() -> None:
    recorder = Recorder((404, fixture("ollama", "show_unknown_model")))
    adapter = adapter_for(recorder, "does-not-exist:latest")
    status = await adapter.test_connection()
    await adapter.aclose()

    assert status.ok is False and status.native_tool_calling is None
    assert "model 'does-not-exist:latest' not found" in status.message
    assert "ollama pull does-not-exist:latest" in status.message
    assert status.details["status_code"] == 404


async def test_connection_reports_an_unreachable_server_without_raising() -> None:
    recorder = Recorder(httpx.ConnectError("All connection attempts failed"))
    adapter = adapter_for(recorder)
    status = await adapter.test_connection()
    await adapter.aclose()

    assert status.ok is False
    assert "could not reach ollama at http://localhost:11434" in status.message
    assert "ollama serve" in status.message
    assert status.details["transient"] is True


async def test_connection_detects_tools_rejected_by_the_server() -> None:
    recorder = Recorder(
        fixture("ollama", "show_legacy_no_capabilities"),
        (400, fixture("ollama", "error_tools_unsupported")),
        fixture("ollama", "chat_text"),
    )
    adapter = adapter_for(recorder)
    status = await adapter.test_connection()
    await adapter.aclose()

    assert status.ok is True and status.native_tool_calling is False
    assert status.details["tools_accepted"] is False
    assert "does not support tools" in status.details["tools_rejection"]
    assert adapter.capabilities().native_tool_calling is False
