"""Gemini generateContent adapter: request shape, response parsing, ids, thought signatures.

All payloads are documentation-derived (see ``fixtures/README.md``); nothing was captured live.
"""

from __future__ import annotations

import copy

import pytest
from providers_support import (
    API_KEY,
    ASSISTANT_TEXT,
    FOLLOW_UP,
    PARIS_RESULT,
    QUESTION,
    SYSTEM,
    WEATHER_TOOL,
    Recorder,
    conversation,
    fixture,
    model_config,
    opening,
    sampling,
)
from rlgym_core import Message, SamplingParams, ToolCall
from rlgym_core.tools import ToolSpec
from rlgym_providers import FatalModelError, GeminiAdapter, TransientModelError
from rlgym_providers.gemini import DUMMY_THOUGHT_SIGNATURE

MODEL = "gemini-2.5-flash"
WIRE_DECLARATION = {
    "name": "get_weather",
    "description": "Get the current weather for a city.",
    "parameters": {
        "type": "OBJECT",
        "properties": {"city": {"type": "STRING", "description": "City name"}},
        "required": ["city"],
    },
}
PARIS_OBJECT = {"ok": True, "data": {"city": "Paris", "temp_c": 18, "conditions": "sunny"}}
TOKYO_OBJECT = {"ok": True, "data": {"city": "Tokyo", "temp_c": 24, "conditions": "cloudy"}}


def adapter_for(recorder: Recorder, model: str = MODEL, **overrides) -> GeminiAdapter:
    return GeminiAdapter(model_config("gemini", model, **overrides), transport=recorder.transport)


async def generate(name: str, messages: list[Message] | None = None):
    recorder = Recorder(fixture("gemini", name))
    adapter = adapter_for(recorder)
    try:
        return await adapter.generate(messages or opening(), [WEATHER_TOOL], sampling())
    finally:
        await adapter.aclose()


# ---------------------------------------------------------------------- request shape
async def test_request_shape() -> None:
    recorder = Recorder(fixture("gemini", "generate_text"))
    adapter = adapter_for(recorder)
    extra = {"topP": 0.9, "thinkingConfig": {"includeThoughts": True}}
    await adapter.generate(conversation(), [WEATHER_TOOL], sampling(extra=extra))
    await adapter.aclose()

    request = recorder.requests[0]
    assert request.method == "POST"
    assert str(request.url) == "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    assert request.headers["x-goog-api-key"] == API_KEY
    assert request.headers["content-type"] == "application/json"
    assert API_KEY not in str(request.url)
    assert recorder.body() == {
        "contents": [
            {"role": "user", "parts": [{"text": QUESTION}]},
            {
                "role": "model",
                "parts": [
                    {"text": ASSISTANT_TEXT},
                    {"functionCall": {"name": "get_weather", "args": {"city": "Paris"}}},
                    {"functionCall": {"name": "get_weather", "args": {"city": "Tokyo"}}},
                ],
            },
            {
                # One user turn: a functionResponse per call, in call order, then the follow-up text.
                "role": "user",
                "parts": [
                    {"functionResponse": {"name": "get_weather", "response": PARIS_OBJECT}},
                    {"functionResponse": {"name": "get_weather", "response": TOKYO_OBJECT}},
                    {"text": FOLLOW_UP},
                ],
            },
        ],
        "systemInstruction": {"parts": [{"text": SYSTEM}]},
        "tools": [{"functionDeclarations": [WIRE_DECLARATION]}],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 512,
            "seed": 7,
            "topP": 0.9,
            "thinkingConfig": {"includeThoughts": True},
        },
    }


async def test_minimal_request_and_extra_routing() -> None:
    recorder = Recorder(fixture("gemini", "generate_text"), fixture("gemini", "generate_text"))
    adapter = adapter_for(recorder)
    await adapter.generate([Message(role="user", content="ping")], [], SamplingParams())
    extra = {
        "safetySettings": [{"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_ONLY_HIGH"}],
        "toolConfig": {"functionCallingConfig": {"mode": "AUTO"}},
        "generationConfig": {"topK": 40, "temperature": 0.9},
        "api_version": "v1",
        "contents": [],
        "model": "other",
    }
    await adapter.generate([Message(role="user", content="ping")], [], sampling(seed=2**31 + 5, extra=extra))
    await adapter.aclose()

    assert recorder.body(0) == {"contents": [{"role": "user", "parts": [{"text": "ping"}]}]}
    second = recorder.body(1)
    assert second["safetySettings"] == extra["safetySettings"] and second["toolConfig"] == extra["toolConfig"]
    assert len(second["contents"]) == 1 and "model" not in second and "api_version" not in second
    # A generationConfig dict is merged over the derived values; the seed is folded into int32.
    assert second["generationConfig"] == {"temperature": 0.9, "maxOutputTokens": 512, "seed": 5, "topK": 40}


@pytest.mark.parametrize(
    ("overrides", "model", "url"),
    [
        ({}, "models/gemini-2.5-pro", "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-pro:generateContent"),
        ({"extra_params": {"api_version": "v1"}}, MODEL, "https://generativelanguage.googleapis.com/v1/models/gemini-2.5-flash:generateContent"),
        ({"endpoint": "https://proxy.example.test/google/v1beta/"}, MODEL, "https://proxy.example.test/google/v1beta/models/gemini-2.5-flash:generateContent"),
        ({"endpoint": "https://proxy.example.test"}, "tunedModels/my model", "https://proxy.example.test/v1beta/tunedModels/my%20model:generateContent"),
    ],
)
async def test_url_construction(overrides: dict, model: str, url: str) -> None:
    recorder = Recorder(fixture("gemini", "generate_text"))
    adapter = adapter_for(recorder, model, **overrides)
    await adapter.generate([Message(role="user", content="ping")], [], SamplingParams())
    await adapter.aclose()
    assert str(recorder.requests[0].url) == url


async def test_tool_schema_is_converted_without_touching_the_callers_schema() -> None:
    schema = {
        "type": "object",
        "properties": {
            "ticket": {"$ref": "#/definitions/TicketRef"},
            "note": {"type": ["string", "null"], "description": "Optional note", "maxLength": 200},
        },
        "required": ["ticket"],
        "additionalProperties": False,
        "definitions": {"TicketRef": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"], "additionalProperties": False}},
    }
    untouched = copy.deepcopy(schema)
    tools = [ToolSpec(name="annotate", description="Annotate a ticket.", input_schema=schema), ToolSpec(name="ping", description="No arguments.", input_schema={"type": "object", "properties": {}, "additionalProperties": False})]
    recorder = Recorder(fixture("gemini", "generate_text"))
    adapter = adapter_for(recorder)
    await adapter.generate(opening(), tools, SamplingParams())
    await adapter.aclose()

    assert schema == untouched
    assert recorder.body()["tools"] == [
        {
            "functionDeclarations": [
                {
                    "name": "annotate",
                    "description": "Annotate a ticket.",
                    "parameters": {
                        "type": "OBJECT",
                        "properties": {
                            "ticket": {"type": "OBJECT", "properties": {"id": {"type": "STRING"}}, "required": ["id"]},
                            "note": {"type": "STRING", "description": "Optional note", "maxLength": 200, "nullable": True},
                        },
                        "required": ["ticket"],
                    },
                },
                # A tool without arguments is declared without a ``parameters`` schema.
                {"name": "ping", "description": "No arguments."},
            ]
        }
    ]


# ---------------------------------------------------------------------- response parsing
async def test_single_function_call_gets_a_generated_id() -> None:
    response = await generate("generate_single_function_call")
    message = response.message
    assert message.content is None
    assert [(c.id, c.name, c.arguments, c.parse_error) for c in message.tool_calls] == [
        ("call_1_0", "get_weather", {"city": "Paris"}, None)
    ]
    assert response.finish_reason == "STOP"
    assert (response.usage.tokens_in, response.usage.tokens_out, response.usage.reported) == (96, 15, True)
    assert response.provider_response_id == "doc-response-single"
    assert response.resolved_model == "gemini-2.5-flash"
    assert response.protocol_error is None


async def test_parallel_function_calls_get_ids_by_turn_and_position() -> None:
    history = [*conversation(), Message(role="assistant", content="Paris is cooler."), Message(role="user", content="Check again.")]
    response = await generate("generate_parallel_function_calls", history)
    # Two assistant turns precede this one, so this is turn 3.
    assert [(c.id, c.arguments) for c in response.message.tool_calls] == [
        ("call_3_0", {"city": "Paris"}),
        ("call_3_1", {"city": "Tokyo"}),
    ]
    # thoughtsTokenCount is billed output that candidatesTokenCount does not include.
    assert (response.usage.tokens_in, response.usage.tokens_out) == (101, 34 + 58)


async def test_plain_text_answer_and_usage_absent() -> None:
    text = await generate("generate_text")
    assert (text.message.content, text.message.tool_calls, text.finish_reason) == ("Pong.", [], "STOP")
    absent = await generate("generate_usage_absent")
    assert (absent.usage.tokens_in, absent.usage.tokens_out, absent.usage.reported) == (0, 0, False)


async def test_thought_summary_is_the_reasoning_summary_verbatim() -> None:
    payload = fixture("gemini", "generate_thought_summary_function_call")
    recorder = Recorder(payload)
    extra = {"thinkingConfig": {"includeThoughts": True}}
    adapter = adapter_for(recorder, extra_params=extra)
    assert adapter.capabilities().reasoning_summaries is True
    response = await adapter.generate(opening(), [WEATHER_TOOL], sampling(extra=extra))
    await adapter.aclose()

    assert response.message.reasoning_summary == payload["candidates"][0]["content"]["parts"][0]["text"]
    assert response.message.content is None
    assert [c.id for c in response.message.tool_calls] == ["call_1_0"]
    assert (response.usage.tokens_in, response.usage.tokens_out) == (96, 15 + 64)


async def test_malformed_function_call_is_reported_as_a_protocol_error() -> None:
    response = await generate("generate_malformed_function_call")
    assert response.message.tool_calls == [] and response.message.content is None
    assert response.finish_reason == "MALFORMED_FUNCTION_CALL"
    assert response.protocol_error is not None
    assert "MALFORMED_FUNCTION_CALL" in response.protocol_error
    assert "print(default_api.get_weather(city='Paris'" in response.protocol_error


async def test_non_object_arguments_become_a_parse_error() -> None:
    response = await generate("generate_malformed_args")
    (call,) = response.message.tool_calls
    assert (call.id, call.name, call.arguments) == ("call_1_0", "get_weather", {})
    assert call.parse_error is not None and "JSON" in call.parse_error
    assert response.protocol_error is None


async def test_blocked_prompt_is_fatal_and_empty_candidates_are_transient() -> None:
    with pytest.raises(FatalModelError, match="blockReason=SAFETY"):
        await generate("generate_prompt_blocked")
    adapter = adapter_for(Recorder({"candidates": []}))
    with pytest.raises(TransientModelError, match="without candidates"):
        await adapter.generate(opening(), [], sampling())
    await adapter.aclose()


# ---------------------------------------------------------------------- echoing a response back
async def test_parts_are_replayed_unchanged_and_results_carry_names_and_provider_ids() -> None:
    payload = fixture("gemini", "generate_parallel_function_calls")
    recorder = Recorder(payload, fixture("gemini", "generate_text"))
    adapter = adapter_for(recorder, "gemini-3-pro-preview")
    messages = opening()
    reply = (await adapter.generate(messages, [WEATHER_TOOL], sampling())).message
    assert [c.id for c in reply.tool_calls] == ["call_1_0", "call_1_1"]
    messages += [
        reply,
        # No ``name`` on the tool messages: the function name is found through the generated id.
        Message(role="tool", tool_call_id="call_1_0", content=PARIS_RESULT),
        Message(role="tool", tool_call_id="call_1_1", content="plain text result"),
    ]
    await adapter.generate(messages, [WEATHER_TOOL], sampling())
    await adapter.aclose()

    contents = recorder.body()["contents"]
    # thoughtSignature and the provider's own functionCall ids come back exactly as received.
    assert contents[1] == {"role": "model", "parts": payload["candidates"][0]["content"]["parts"]}
    assert contents[2] == {
        "role": "user",
        "parts": [
            {"functionResponse": {"name": "get_weather", "response": PARIS_OBJECT, "id": "fc_doc_paris"}},
            {"functionResponse": {"name": "get_weather", "response": {"result": "plain text result"}, "id": "fc_doc_tokyo"}},
        ],
    }


async def test_thought_parts_are_replayed_too() -> None:
    payload = fixture("gemini", "generate_thought_summary_function_call")
    recorder = Recorder(payload, fixture("gemini", "generate_text"))
    adapter = adapter_for(recorder)
    messages = opening()
    reply = (await adapter.generate(messages, [WEATHER_TOOL], sampling())).message
    messages += [reply, Message(role="tool", tool_call_id="call_1_0", name="get_weather", content=PARIS_RESULT)]
    await adapter.generate(messages, [WEATHER_TOOL], sampling())
    await adapter.aclose()
    assert recorder.body()["contents"][1]["parts"] == payload["candidates"][0]["content"]["parts"]


async def test_rebuilt_function_calls_get_the_documented_dummy_signature_on_gemini_3() -> None:
    stored = Message(
        role="assistant",
        tool_calls=[
            ToolCall(id="call_1_0", name="get_weather", arguments={"city": "Paris"}),
            ToolCall(id="call_1_1", name="get_weather", arguments={"city": "Tokyo"}),
        ],
    )
    history = [*opening(), stored, Message(role="tool", tool_call_id="call_1_0", content="{}"), Message(role="tool", tool_call_id="call_1_1", content="{}")]
    bodies = {}
    for model in ("gemini-3-pro-preview", "gemini-2.5-flash"):
        recorder = Recorder(fixture("gemini", "generate_text"))
        adapter = adapter_for(recorder, model)
        await adapter.generate(history, [WEATHER_TOOL], sampling())
        await adapter.aclose()
        bodies[model] = recorder.body()["contents"][1]["parts"]

    assert bodies["gemini-3-pro-preview"] == [
        {"functionCall": {"name": "get_weather", "args": {"city": "Paris"}}, "thoughtSignature": DUMMY_THOUGHT_SIGNATURE},
        {"functionCall": {"name": "get_weather", "args": {"city": "Tokyo"}}},
    ]
    assert bodies["gemini-2.5-flash"] == [
        {"functionCall": {"name": "get_weather", "args": {"city": "Paris"}}},
        {"functionCall": {"name": "get_weather", "args": {"city": "Tokyo"}}},
    ]


async def test_empty_model_turn_is_skipped_and_neighbouring_user_turns_merge() -> None:
    recorder = Recorder(fixture("gemini", "generate_text"))
    adapter = adapter_for(recorder)
    history = [*opening(), Message(role="assistant", content=None), Message(role="user", content='{"ok": false}')]
    await adapter.generate(history, [], sampling())
    await adapter.aclose()
    assert recorder.body()["contents"] == [
        {"role": "user", "parts": [{"text": "What is the weather in Paris right now?"}, {"text": '{"ok": false}'}]}
    ]
