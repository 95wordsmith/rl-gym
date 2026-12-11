"""Anthropic Messages API adapter: request shape, response parsing, thinking-block echo.

All payloads are documentation-derived (see ``fixtures/README.md``); nothing was captured live.
"""

from __future__ import annotations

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
from rlgym_core import Message, SamplingParams, ToolCall
from rlgym_providers import AnthropicAdapter

MODEL = "claude-sonnet-4-6"
WIRE_TOOL = {
    "name": "get_weather",
    "description": "Get the current weather for a city.",
    "input_schema": WEATHER_TOOL.input_schema,
}
THINKING = {"type": "adaptive", "display": "summarized"}


def adapter_for(recorder: Recorder, **overrides) -> AnthropicAdapter:
    return AnthropicAdapter(model_config("anthropic", MODEL, **overrides), transport=recorder.transport)


async def generate(name: str, messages: list[Message] | None = None):
    recorder = Recorder(fixture("anthropic", name))
    adapter = adapter_for(recorder)
    try:
        return await adapter.generate(messages or opening(), [WEATHER_TOOL], sampling())
    finally:
        await adapter.aclose()


# ---------------------------------------------------------------------- request shape
async def test_request_shape() -> None:
    recorder = Recorder(fixture("anthropic", "message_text"))
    adapter = adapter_for(recorder)
    await adapter.generate(conversation(), [WEATHER_TOOL], sampling(extra={"thinking": THINKING}))
    await adapter.aclose()

    request = recorder.requests[0]
    assert (request.method, str(request.url)) == ("POST", "https://api.anthropic.com/v1/messages")
    assert request.headers["x-api-key"] == API_KEY
    assert request.headers["anthropic-version"] == "2026-10-21"
    assert request.headers["content-type"] == "application/json"
    assert "authorization" not in request.headers and "anthropic-beta" not in request.headers
    assert recorder.body() == {
        "model": MODEL,
        "max_tokens": 512,
        "system": SYSTEM,
        "messages": [
            {"role": "user", "content": [{"type": "text", "text": QUESTION}]},
            {
                "role": "assistant",
                "content": [
                    {"type": "text", "text": ASSISTANT_TEXT},
                    {"type": "tool_use", "id": "call_a", "name": "get_weather", "input": {"city": "Paris"}},
                    {"type": "tool_use", "id": "call_b", "name": "get_weather", "input": {"city": "Tokyo"}},
                ],
            },
            {
                # Both results in ONE user message, in call order, ahead of the follow-up text.
                "role": "user",
                "content": [
                    {"type": "tool_result", "tool_use_id": "call_a", "content": PARIS_RESULT},
                    {"type": "tool_result", "tool_use_id": "call_b", "content": TOKYO_RESULT},
                    {"type": "text", "text": FOLLOW_UP},
                ],
            },
        ],
        "tools": [WIRE_TOOL],
        "thinking": THINKING,
    }
    # temperature and seed were requested but cannot be sent on this API version.
    assert set(adapter.ignored_params) == {"temperature", "seed"}


async def test_max_tokens_default_and_no_system_or_tools_when_absent() -> None:
    recorder = Recorder(fixture("anthropic", "message_text"))
    adapter = adapter_for(recorder)
    await adapter.generate([Message(role="user", content="ping")], [], SamplingParams())
    await adapter.aclose()
    assert recorder.body() == {
        "model": MODEL,
        "max_tokens": 16000,
        "messages": [{"role": "user", "content": [{"type": "text", "text": "ping"}]}],
    }
    assert adapter.ignored_params == {}


async def test_sampling_fields_in_extra_are_not_sent_on_the_current_api_version() -> None:
    recorder = Recorder(fixture("anthropic", "message_text"))
    adapter = adapter_for(recorder)
    extra = {"top_p": 0.9, "top_k": 40, "temperature": 0.5, "stop_sequences": ["END"], "model": "other", "stream": True}
    await adapter.generate(opening(), [], SamplingParams(extra=extra))
    await adapter.aclose()
    body = recorder.body()
    assert body["stop_sequences"] == ["END"]
    assert body["model"] == MODEL
    assert not {"top_p", "top_k", "temperature", "stream"} & set(body)
    assert set(adapter.ignored_params) == {"top_p", "top_k", "temperature"}


async def test_older_api_version_sends_temperature_and_beta_header() -> None:
    recorder = Recorder(fixture("anthropic", "message_text"))
    adapter = adapter_for(recorder)
    extra = {"anthropic_version": "2023-06-01", "anthropic_beta": ["beta-one", "beta-two"], "top_p": 0.9}
    await adapter.generate(opening(), [], sampling(extra=extra))
    await adapter.aclose()

    request = recorder.requests[0]
    assert request.headers["anthropic-version"] == "2023-06-01"
    assert request.headers["anthropic-beta"] == "beta-one,beta-two"
    body = recorder.body()
    assert (body["temperature"], body["top_p"]) == (0.2, 0.9)
    assert "anthropic_version" not in body and "anthropic_beta" not in body and "seed" not in body
    assert set(adapter.ignored_params) == {"seed"}


async def test_max_tokens_is_raised_above_a_manual_thinking_budget() -> None:
    recorder = Recorder(fixture("anthropic", "message_text"))
    adapter = adapter_for(recorder)
    extra = {"thinking": {"type": "enabled", "budget_tokens": 2048}}
    await adapter.generate(opening(), [], sampling(max_output_tokens=512, extra=extra))
    await adapter.aclose()
    assert recorder.body()["max_tokens"] == 2560


async def test_custom_endpoint_with_version_suffix() -> None:
    recorder = Recorder(fixture("anthropic", "message_text"))
    adapter = adapter_for(recorder, endpoint="https://gateway.example.test/anthropic/v1/")
    await adapter.generate(opening(), [], SamplingParams())
    await adapter.aclose()
    assert str(recorder.requests[0].url) == "https://gateway.example.test/anthropic/v1/messages"


async def test_roles_alternate_and_empty_messages_are_not_invented() -> None:
    recorder = Recorder(fixture("anthropic", "message_text"))
    adapter = adapter_for(recorder)
    history = [
        Message(role="system", content="Part one."),
        Message(role="system", content="Part two."),
        Message(role="user", content="first"),
        Message(role="assistant", content=None),
        Message(role="user", content="second"),
        Message(role="user", content=""),
    ]
    await adapter.generate(history, [], SamplingParams())
    await adapter.aclose()
    body = recorder.body()
    assert body["system"] == "Part one.\n\nPart two."
    assert body["messages"] == [
        {"role": "user", "content": [{"type": "text", "text": "first"}, {"type": "text", "text": "second"}]}
    ]


async def test_blank_text_and_empty_tool_results_are_sent_in_a_form_the_api_accepts() -> None:
    recorder = Recorder(fixture("anthropic", "message_text"))
    adapter = adapter_for(recorder)
    history = [
        Message(role="user", content="go"),
        Message(role="assistant", content="  \n", tool_calls=[ToolCall(id="toolu_1", name="get_weather", arguments={"city": "Oslo"})]),
        Message(role="tool", tool_call_id="toolu_1", content=""),
        Message(role="user", content="   "),
    ]
    await adapter.generate(history, [WEATHER_TOOL], SamplingParams())
    await adapter.aclose()
    # No whitespace-only text blocks; a tool result without output has no ``content`` at all.
    assert recorder.body()["messages"] == [
        {"role": "user", "content": [{"type": "text", "text": "go"}]},
        {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_1", "name": "get_weather", "input": {"city": "Oslo"}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_1"}]},
    ]


# ---------------------------------------------------------------------- response parsing
async def test_single_tool_use() -> None:
    response = await generate("message_single_tool_use")
    message = response.message
    assert message.content == "I'll check the current weather in Paris."
    assert [(c.id, c.name, c.arguments, c.parse_error) for c in message.tool_calls] == [
        ("toolu_doc_paris", "get_weather", {"city": "Paris"}, None)
    ]
    assert response.finish_reason == "tool_use"
    assert (response.usage.tokens_in, response.usage.tokens_out, response.usage.reported) == (412, 53, True)
    assert response.provider_response_id == "msg_doc_single"
    assert response.resolved_model == MODEL
    assert message.reasoning_summary is None


async def test_parallel_tool_use_keeps_block_order() -> None:
    response = await generate("message_parallel_tool_use")
    assert response.message.content is None
    assert [(c.id, c.arguments) for c in response.message.tool_calls] == [
        ("toolu_doc_paris", {"city": "Paris"}),
        ("toolu_doc_tokyo", {"city": "Tokyo"}),
    ]


async def test_plain_text_answer() -> None:
    response = await generate("message_text")
    assert response.message.content == "Pong."
    assert response.message.tool_calls == []
    assert response.finish_reason == "end_turn"


async def test_usage_counts_cached_input_tokens_and_handles_absence() -> None:
    thinking = await generate("message_thinking_tool_use")
    # input_tokens (12) excludes cache writes (300) and cache reads (100); all three were sent.
    assert (thinking.usage.tokens_in, thinking.usage.tokens_out, thinking.usage.reported) == (412, 148, True)
    absent = await generate("message_usage_absent")
    assert (absent.usage.tokens_in, absent.usage.tokens_out, absent.usage.reported) == (0, 0, False)


async def test_non_object_tool_input_becomes_a_parse_error() -> None:
    response = await generate("message_malformed_input")
    (call,) = response.message.tool_calls
    assert (call.id, call.name, call.arguments) == ("toolu_doc_malformed", "get_weather", {})
    assert call.parse_error is not None and "JSON" in call.parse_error
    assert response.finish_reason == "max_tokens"


# ---------------------------------------------------------------------- thinking
async def test_thinking_text_is_the_reasoning_summary_and_blocks_are_echoed_unchanged() -> None:
    payload = fixture("anthropic", "message_thinking_tool_use")
    recorder = Recorder(payload, fixture("anthropic", "message_text"))
    adapter = adapter_for(recorder, extra_params={"thinking": THINKING})
    assert adapter.capabilities().reasoning_summaries is True
    messages = opening()
    reply = (await adapter.generate(messages, [WEATHER_TOOL], sampling(extra={"thinking": THINKING}))).message

    assert reply.reasoning_summary == payload["content"][0]["thinking"]
    assert reply.content == "Let me look that up."
    assert [c.id for c in reply.tool_calls] == ["toolu_doc_thinking"]

    messages += [reply, Message(role="tool", tool_call_id="toolu_doc_thinking", name="get_weather", content=PARIS_RESULT)]
    await adapter.generate(messages, [WEATHER_TOOL], sampling(extra={"thinking": THINKING}))
    await adapter.aclose()

    sent = recorder.body()["messages"]
    # thinking (with signature), redacted_thinking, text and tool_use: exactly as received, same order.
    assert sent[1] == {"role": "assistant", "content": payload["content"]}
    assert sent[2] == {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_doc_thinking", "content": PARIS_RESULT}]}


async def test_omitted_thinking_has_no_summary_but_is_still_echoed() -> None:
    payload = fixture("anthropic", "message_omitted_thinking_tool_use")
    recorder = Recorder(payload, fixture("anthropic", "message_text"))
    adapter = adapter_for(recorder)
    assert adapter.capabilities().reasoning_summaries is False
    messages = opening()
    reply = (await adapter.generate(messages, [WEATHER_TOOL], sampling())).message
    assert reply.reasoning_summary is None

    messages += [reply, Message(role="tool", tool_call_id="toolu_doc_omitted", name="get_weather", content=PARIS_RESULT)]
    await adapter.generate(messages, [WEATHER_TOOL], sampling())
    await adapter.aclose()
    echoed = recorder.body()["messages"][1]["content"]
    assert echoed[0] == {"type": "thinking", "thinking": "", "signature": "ZG9jLWV4YW1wbGUtb21pdHRlZC1zaWduYXR1cmU="}
    assert echoed == payload["content"]


async def test_history_is_identical_from_one_request_to_the_next() -> None:
    """Signed thinking is bound to the earlier conversation: what was sent once must not change."""
    recorder = Recorder(
        fixture("anthropic", "message_thinking_tool_use"),
        fixture("anthropic", "message_single_tool_use"),
        fixture("anthropic", "message_text"),
    )
    adapter = adapter_for(recorder)
    messages = conversation()
    for call_id in ("toolu_doc_thinking", "toolu_doc_paris"):
        reply = (await adapter.generate(messages, [WEATHER_TOOL], sampling())).message
        messages += [reply, Message(role="tool", tool_call_id=call_id, name="get_weather", content=PARIS_RESULT)]
    await adapter.generate(messages, [WEATHER_TOOL], sampling())
    await adapter.aclose()

    first, second, third = (recorder.body(index) for index in range(3))
    assert first["system"] == second["system"] == third["system"]
    assert first["tools"] == second["tools"] == third["tools"]
    assert second["messages"][: len(first["messages"])] == first["messages"]
    assert third["messages"][: len(second["messages"])] == second["messages"]


async def test_message_without_provider_state_is_rebuilt_from_text_and_tool_calls() -> None:
    recorder = Recorder(fixture("anthropic", "message_text"))
    adapter = adapter_for(recorder)
    stored = Message(role="assistant", content="Checking.", tool_calls=[ToolCall(id="toolu_x", name="get_weather", arguments={"city": "Oslo"})])
    history = [*opening(), stored, Message(role="tool", tool_call_id="toolu_x", name="get_weather", content="{}")]
    await adapter.generate(history, [WEATHER_TOOL], sampling())
    await adapter.aclose()
    assert recorder.body()["messages"][1] == {
        "role": "assistant",
        "content": [
            {"type": "text", "text": "Checking."},
            {"type": "tool_use", "id": "toolu_x", "name": "get_weather", "input": {"city": "Oslo"}},
        ],
    }
