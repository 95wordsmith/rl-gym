"""OpenAI Chat Completions adapter: request shape and response parsing (OpenAI and compatible servers)."""

from __future__ import annotations

import pytest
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
from rlgym_providers import FatalModelError, OpenAIChatAdapter, TransientModelError

WIRE_TOOL = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Get the current weather for a city.",
        "parameters": WEATHER_TOOL.input_schema,
    },
}


def wire_call(call_id: str, arguments: str) -> dict:
    return {"id": call_id, "type": "function", "function": {"name": "get_weather", "arguments": arguments}}


WIRE_CONVERSATION = [
    {"role": "system", "content": SYSTEM},
    {"role": "user", "content": QUESTION},
    {
        "role": "assistant",
        "content": ASSISTANT_TEXT,
        "tool_calls": [wire_call("call_a", '{"city": "Paris"}'), wire_call("call_b", '{"city": "Tokyo"}')],
    },
    {"role": "tool", "tool_call_id": "call_a", "content": PARIS_RESULT},
    {"role": "tool", "tool_call_id": "call_b", "content": TOKYO_RESULT},
    {"role": "user", "content": FOLLOW_UP},
]


# ---------------------------------------------------------------------- request shape
async def test_openai_request_shape() -> None:
    recorder = Recorder(fixture("openai", "chat_text"))
    adapter = OpenAIChatAdapter(model_config("openai", "gpt-4.1"), transport=recorder.transport)
    await adapter.generate(conversation(), [WEATHER_TOOL], sampling(extra={"top_p": 0.9}))
    await adapter.aclose()

    request = recorder.requests[0]
    assert (request.method, str(request.url)) == ("POST", "https://api.openai.com/v1/chat/completions")
    assert request.headers["authorization"] == f"Bearer {API_KEY}"
    assert request.headers["content-type"] == "application/json"
    assert recorder.body() == {
        "model": "gpt-4.1",
        "messages": WIRE_CONVERSATION,
        "tools": [WIRE_TOOL],
        "temperature": 0.2,
        "max_completion_tokens": 512,
        "seed": 7,
        "top_p": 0.9,
    }


async def test_compatible_request_uses_max_tokens_and_needs_no_key() -> None:
    recorder = Recorder(fixture("openai_compatible", "chat_text"))
    adapter = OpenAIChatAdapter(model_config("openai_compatible", "llama3.2:latest"), transport=recorder.transport)
    await adapter.generate(conversation(), [WEATHER_TOOL], sampling())
    await adapter.aclose()

    request = recorder.requests[0]
    assert str(request.url) == "http://compat.test/v1/chat/completions"
    assert "authorization" not in request.headers
    assert recorder.body() == {
        "model": "llama3.2:latest",
        "messages": WIRE_CONVERSATION,
        "tools": [WIRE_TOOL],
        "temperature": 0.2,
        "max_tokens": 512,
        "seed": 7,
    }


async def test_unset_sampling_parameters_and_tools_are_left_out() -> None:
    recorder = Recorder(fixture("openai", "chat_text"))
    adapter = OpenAIChatAdapter(model_config("openai", "gpt-4.1"), transport=recorder.transport)
    await adapter.generate(opening(), [], SamplingParams())
    await adapter.aclose()
    assert set(recorder.body()) == {"model", "messages"}


@pytest.mark.parametrize(
    ("endpoint", "url"),
    [
        ("http://localhost:8000", "http://localhost:8000/v1/chat/completions"),
        ("http://localhost:8000/", "http://localhost:8000/v1/chat/completions"),
        ("http://localhost:11434/v1/", "http://localhost:11434/v1/chat/completions"),
        ("https://openrouter.ai/api/v1", "https://openrouter.ai/api/v1/chat/completions"),
        ("http://localhost:1234/v1/chat/completions", "http://localhost:1234/v1/chat/completions"),
    ],
)
async def test_compatible_endpoint_normalisation(endpoint: str, url: str) -> None:
    recorder = Recorder(fixture("openai_compatible", "chat_text"))
    adapter = OpenAIChatAdapter(model_config("openai_compatible", endpoint=endpoint, api_key=API_KEY), transport=recorder.transport)
    await adapter.generate(opening(), [], SamplingParams())
    await adapter.aclose()
    assert str(recorder.requests[0].url) == url
    assert recorder.requests[0].headers["authorization"] == f"Bearer {API_KEY}"


async def test_extra_cannot_replace_model_messages_or_enable_streaming() -> None:
    recorder = Recorder(fixture("openai", "chat_text"))
    adapter = OpenAIChatAdapter(model_config("openai", "gpt-4.1"), transport=recorder.transport)
    extra = {"model": "other", "messages": [], "stream": True, "n": 3, "max_tokens": 64, "reasoning_effort": "low"}
    await adapter.generate(opening(), [], sampling(extra=extra))
    await adapter.aclose()
    body = recorder.body()
    assert body["model"] == "gpt-4.1" and len(body["messages"]) == 2
    assert "stream" not in body and "n" not in body
    assert body["reasoning_effort"] == "low"
    # An explicit limit in the extra parameters replaces the configured one instead of sending both.
    assert body["max_tokens"] == 64 and "max_completion_tokens" not in body


# ---------------------------------------------------------------------- response parsing (documentation-derived)
async def generate(provider: str, name: str, messages: list[Message] | None = None, model: str = "test-model"):
    recorder = Recorder(fixture(provider, name))
    adapter = OpenAIChatAdapter(model_config(provider, model), transport=recorder.transport)
    try:
        return await adapter.generate(messages or opening(), [WEATHER_TOOL], sampling())
    finally:
        await adapter.aclose()


async def test_openai_single_tool_call() -> None:
    response = await generate("openai", "chat_single_tool_call")
    message = response.message
    assert message.role == "assistant" and message.content is None
    assert [(c.id, c.name, c.arguments, c.parse_error) for c in message.tool_calls] == [
        ("call_doc_paris", "get_weather", {"city": "Paris"}, None)
    ]
    assert response.finish_reason == "tool_calls"
    assert (response.usage.tokens_in, response.usage.tokens_out, response.usage.reported) == (82, 17, True)
    assert response.provider_response_id == "chatcmpl-doc-single"
    assert response.resolved_model == "gpt-4.1-2025-04-14"
    assert response.latency_ms >= 0
    assert message.reasoning_summary is None and response.protocol_error is None


async def test_openai_parallel_tool_calls_keep_their_order() -> None:
    response = await generate("openai", "chat_parallel_tool_calls")
    assert [(c.id, c.arguments) for c in response.message.tool_calls] == [
        ("call_doc_paris", {"city": "Paris"}),
        ("call_doc_tokyo", {"city": "Tokyo"}),
    ]


async def test_openai_plain_text_answer() -> None:
    response = await generate("openai", "chat_text")
    assert response.message.content == "Pong."
    assert response.message.tool_calls == []
    assert response.finish_reason == "stop"
    assert response.message.provider_state is None


async def test_openai_malformed_arguments_become_a_parse_error_not_an_exception() -> None:
    response = await generate("openai", "chat_malformed_arguments")
    (call,) = response.message.tool_calls
    assert (call.id, call.name, call.arguments) == ("call_doc_cut", "get_weather", {})
    assert call.parse_error is not None and "not valid JSON" in call.parse_error
    assert '{"city": "Paris"' in call.parse_error
    assert response.finish_reason == "length"


async def test_openai_usage_absent_is_flagged() -> None:
    response = await generate("openai", "chat_usage_absent")
    assert (response.usage.tokens_in, response.usage.tokens_out, response.usage.reported) == (0, 0, False)


async def test_openai_refusal_text_is_the_reply() -> None:
    response = await generate("openai", "chat_refusal")
    assert response.message.content == "I'm sorry, but I can't help with that."


# ---------------------------------------------------------------------- response parsing (live Ollama /v1 captures)
async def test_compatible_single_tool_call_from_live_capture() -> None:
    response = await generate("openai_compatible", "chat_single_tool_call")
    (call,) = response.message.tool_calls
    assert (call.id, call.name, call.arguments, call.parse_error) == ("call_uhjoqc3s", "get_weather", {"city": "Paris"}, None)
    assert response.message.content is None
    assert response.finish_reason == "tool_calls"
    assert (response.usage.tokens_in, response.usage.tokens_out, response.usage.reported) == (176, 13, True)
    assert response.provider_response_id == "chatcmpl-899"
    assert response.resolved_model == "llama3.2:latest"


async def test_compatible_parallel_tool_calls_from_live_capture() -> None:
    response = await generate("openai_compatible", "chat_parallel_tool_calls")
    assert [(c.id, c.arguments) for c in response.message.tool_calls] == [
        ("call_t3owkn6g", {"city": "Paris"}),
        ("call_uaxvbbp8", {"city": "Tokyo"}),
    ]


async def test_compatible_text_answers_from_live_captures() -> None:
    assert (await generate("openai_compatible", "chat_text")).message.content == "Pong"
    final = await generate("openai_compatible", "chat_after_tool_result")
    assert final.message.content == "The current weather in Paris is sunny with a temperature of 18 degrees Celsius."
    assert final.finish_reason == "stop"


async def test_compatible_reasoning_is_copied_verbatim() -> None:
    payload = fixture("openai_compatible", "chat_reasoning_tool_call")
    recorder = Recorder(payload)
    adapter = OpenAIChatAdapter(model_config("openai_compatible", "qwen3:14b"), transport=recorder.transport)
    assert adapter.capabilities().reasoning_summaries is False
    response = await adapter.generate(opening(), [WEATHER_TOOL], sampling())
    await adapter.aclose()
    assert response.message.reasoning_summary == payload["choices"][0]["message"]["reasoning"]
    assert response.message.tool_calls[0].id == "call_0ziwe1pe"
    assert adapter.capabilities().reasoning_summaries is True


async def test_compatible_malformed_arguments_and_missing_usage() -> None:
    malformed = await generate("openai_compatible", "chat_malformed_arguments")
    assert malformed.message.tool_calls[0].arguments == {}
    assert "not valid JSON" in (malformed.message.tool_calls[0].parse_error or "")
    assert (await generate("openai_compatible", "chat_usage_absent")).usage.reported is False


# ---------------------------------------------------------------------- echoing a response back
async def test_tool_call_arguments_are_echoed_byte_for_byte() -> None:
    first = fixture("openai", "chat_single_tool_call")
    recorder = Recorder(first, fixture("openai", "chat_text"))
    adapter = OpenAIChatAdapter(model_config("openai", "gpt-4.1"), transport=recorder.transport)
    messages = opening()
    reply = (await adapter.generate(messages, [WEATHER_TOOL], sampling())).message
    messages += [reply, Message(role="tool", tool_call_id=reply.tool_calls[0].id, name="get_weather", content=PARIS_RESULT)]
    await adapter.generate(messages, [WEATHER_TOOL], sampling())
    await adapter.aclose()

    assert recorder.body()["messages"][2:] == [
        # '{"city":"Paris"}' exactly as the provider wrote it (json.dumps would add a space).
        {"role": "assistant", "content": "", "tool_calls": [wire_call("call_doc_paris", '{"city":"Paris"}')]},
        {"role": "tool", "tool_call_id": "call_doc_paris", "content": PARIS_RESULT},
    ]


async def test_unparsable_arguments_are_echoed_unchanged() -> None:
    recorder = Recorder(fixture("openai", "chat_malformed_arguments"), fixture("openai", "chat_text"))
    adapter = OpenAIChatAdapter(model_config("openai", "gpt-4.1"), transport=recorder.transport)
    messages = opening()
    reply = (await adapter.generate(messages, [WEATHER_TOOL], sampling())).message
    messages += [reply, Message(role="tool", tool_call_id="call_doc_cut", name="get_weather", content='{"ok": false}')]
    await adapter.generate(messages, [WEATHER_TOOL], sampling())
    await adapter.aclose()
    assert recorder.body()["messages"][2]["tool_calls"] == [wire_call("call_doc_cut", '{"city": "Paris"')]


async def test_openrouter_reasoning_details_are_passed_back_unmodified() -> None:
    payload = fixture("openai_compatible", "chat_reasoning_details")
    recorder = Recorder(payload, fixture("openai_compatible", "chat_text"))
    adapter = OpenAIChatAdapter(model_config("openai_compatible", "example/reasoning-model"), transport=recorder.transport)
    messages = opening()
    reply = (await adapter.generate(messages, [WEATHER_TOOL], sampling())).message
    assert reply.reasoning_summary == "The user wants the weather in Paris, so I should call get_weather."
    messages += [reply, Message(role="tool", tool_call_id="call_doc_reasoning", name="get_weather", content=PARIS_RESULT)]
    await adapter.generate(messages, [WEATHER_TOOL], sampling())
    await adapter.aclose()
    echoed = recorder.body()["messages"][2]
    assert echoed["reasoning_details"] == payload["choices"][0]["message"]["reasoning_details"]
    assert "reasoning" not in echoed


# ---------------------------------------------------------------------- unsupported parameters
async def test_rejected_max_tokens_is_renamed_and_remembered() -> None:
    recorder = Recorder(
        (400, fixture("openai", "error_400_unsupported_max_tokens")),
        fixture("openai", "chat_text"),
        fixture("openai", "chat_text"),
    )
    adapter = OpenAIChatAdapter(model_config("openai_compatible", "o-series-behind-a-proxy"), transport=recorder.transport)
    response = await adapter.generate(opening(), [], sampling())
    await adapter.generate(opening(), [], sampling())
    await adapter.aclose()

    assert response.message.content == "Pong."
    first, retry, later = (recorder.body(index) for index in range(3))
    assert first["max_tokens"] == 512 and "max_completion_tokens" not in first
    assert retry["max_completion_tokens"] == 512 and "max_tokens" not in retry
    assert later["max_completion_tokens"] == 512 and "max_tokens" not in later
    assert adapter.ignored_params == {}


async def test_rejected_temperature_is_dropped_and_reported() -> None:
    recorder = Recorder(
        (400, fixture("openai", "error_400_unsupported_temperature")),
        fixture("openai", "chat_text"),
        fixture("openai", "chat_text"),
    )
    adapter = OpenAIChatAdapter(model_config("openai", "gpt-reasoning"), transport=recorder.transport)
    await adapter.generate(opening(), [], sampling(temperature=0))
    await adapter.generate(opening(), [], sampling(temperature=0))
    await adapter.aclose()

    assert "temperature" in recorder.body(0)
    assert "temperature" not in recorder.body(1) and "temperature" not in recorder.body(2)
    assert recorder.body(1)["seed"] == 7
    assert list(adapter.ignored_params) == ["temperature"]


async def test_pydantic_style_rejection_of_seed_is_handled() -> None:
    recorder = Recorder((422, fixture("openai_compatible", "error_422_extra_field")), fixture("openai_compatible", "chat_text"))
    adapter = OpenAIChatAdapter(model_config("openai_compatible"), transport=recorder.transport)
    await adapter.generate(opening(), [], sampling())
    await adapter.aclose()
    assert "seed" in recorder.body(0) and "seed" not in recorder.body(1)
    assert "seed" in adapter.ignored_params


async def test_other_bad_requests_are_not_retried() -> None:
    recorder = Recorder((400, fixture("openai", "error_400_invalid_request")))
    adapter = OpenAIChatAdapter(model_config("openai", "gpt-4.1"), transport=recorder.transport)
    with pytest.raises(FatalModelError, match="Invalid schema for function"):
        await adapter.generate(opening(), [WEATHER_TOOL], sampling())
    await adapter.aclose()
    assert len(recorder.requests) == 1


# ---------------------------------------------------------------------- malformed success bodies
async def test_error_inside_a_successful_response_is_raised() -> None:
    recorder = Recorder({"error": {"message": "upstream provider overloaded", "code": 503}}, {"error": {"message": "bad request"}})
    adapter = OpenAIChatAdapter(model_config("openai_compatible"), transport=recorder.transport)
    with pytest.raises(TransientModelError, match="upstream provider overloaded"):
        await adapter.generate(opening(), [], sampling())
    with pytest.raises(FatalModelError, match="bad request"):
        await adapter.generate(opening(), [], sampling())
    await adapter.aclose()


async def test_response_without_choices_is_transient() -> None:
    adapter = OpenAIChatAdapter(model_config("openai_compatible"), transport=Recorder({"id": "x", "choices": []}).transport)
    with pytest.raises(TransientModelError, match="without choices"):
        await adapter.generate(opening(), [], sampling())
    await adapter.aclose()


async def test_non_string_tool_call_ids_and_nameless_calls_do_not_raise() -> None:
    payload = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {"id": 7, "type": "function", "function": {"name": "get_weather", "arguments": "{}"}},
                        {"id": "call_x", "type": "function", "function": {"arguments": "{}"}},
                        "junk",
                    ],
                }
            }
        ]
    }
    adapter = OpenAIChatAdapter(model_config("openai_compatible"), transport=Recorder(payload).transport)
    response = await adapter.generate(opening(), [WEATHER_TOOL], sampling())
    await adapter.aclose()
    first, second, third = response.message.tool_calls
    assert (first.id, first.name, first.parse_error) == ("call_1_0", "get_weather", None)
    assert second.id == "call_x" and second.name == "" and "without a function name" in (second.parse_error or "")
    assert third.id == "call_1_2" and third.parse_error is not None
    assert response.finish_reason is None and response.usage.reported is False


async def test_content_parts_and_object_arguments_are_tolerated() -> None:
    payload = {
        "choices": [
            {
                "finish_reason": "tool_calls",
                "message": {
                    "role": "assistant",
                    "content": [{"type": "text", "text": "Checking "}, {"type": "text", "text": "now."}],
                    "tool_calls": [{"type": "function", "function": {"name": "get_weather", "arguments": {"city": "Paris"}}}],
                },
            }
        ]
    }
    adapter = OpenAIChatAdapter(model_config("openai_compatible"), transport=Recorder(payload).transport)
    history = [*opening(), Message(role="assistant", content="earlier"), Message(role="user", content="again")]
    response = await adapter.generate(history, [WEATHER_TOOL], sampling())
    await adapter.aclose()
    assert response.message.content == "Checking now."
    (call,) = response.message.tool_calls
    # No id from the server: a deterministic one is generated from the turn and the position.
    assert (call.id, call.arguments, call.parse_error) == ("call_2_0", {"city": "Paris"}, None)
