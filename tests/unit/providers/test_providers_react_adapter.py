"""ReActAdapter: prompt construction, history rewriting, response conversion, stop sequences."""

from __future__ import annotations

import json

import pytest
from providers_support import PARIS_RESULT, WEATHER_TOOL, Recorder, fixture, model_config, opening, sampling
from rlgym_core import Capabilities, ConnectionStatus, Message, ModelResponse, SamplingParams, ToolCall, Usage
from rlgym_core.tools import SUBMIT_FINAL_ANSWER_TOOL, ToolSpec
from rlgym_providers import ModelAdapter, ReActAdapter, create_adapter, rewrite_history
from rlgym_providers.react import STOP_SEQUENCE, build_system_message, protocol_instructions, render_tool

ACTION_REPLY = 'Thought: I need the weather.\nAction: get_weather\nAction Input: {"city": "Paris"}'
SUBMIT_TOOL = ToolSpec(
    name=SUBMIT_FINAL_ANSWER_TOOL,
    description="Submit the final answer.",
    input_schema={"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]},
)


class TextOnlyModel:
    """A chat adapter for a model without tool calling: replies with queued texts and records its inputs."""

    def __init__(self, *replies: str | None, finish_reason: str = "stop", reasoning: str | None = None) -> None:
        self.config = model_config("openai_compatible", "text-only")
        self.replies = list(replies)
        self.finish_reason = finish_reason
        self.reasoning = reasoning
        self.calls: list[tuple[list[Message], list[ToolSpec], SamplingParams]] = []
        self.closed = False

    async def generate(self, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> ModelResponse:
        self.calls.append((messages, tools, params))
        return ModelResponse(
            message=Message(role="assistant", content=self.replies.pop(0), reasoning_summary=self.reasoning),
            finish_reason=self.finish_reason,
            usage=Usage(tokens_in=40, tokens_out=12),
            provider_response_id="resp-1",
            resolved_model="text-only-v1",
            latency_ms=3.5,
        )

    def capabilities(self) -> Capabilities:
        return Capabilities(native_tool_calling=False, parallel_tool_calls=False, max_context=4096, reasoning_summaries=True)

    async def test_connection(self) -> ConnectionStatus:
        return ConnectionStatus(ok=True, latency_ms=1.0, message="fine", native_tool_calling=False, details={"provider": "fake"})

    async def aclose(self) -> None:
        self.closed = True


# ---------------------------------------------------------------------- prompt
def test_system_message_gets_the_protocol_and_the_tool_catalogue() -> None:
    text = build_system_message("You are a weather assistant.\n", [WEATHER_TOOL])
    assert text.startswith("You are a weather assistant.\n\n# Tool protocol\n\n")
    assert protocol_instructions() in text
    for fragment in ("Thought:", "Action: <the name of one tool", "Action Input: <one JSON object", "Observation: <tool result as JSON>", "Final Answer: <your final message>"):
        assert fragment in text
    assert text.endswith("## Available tools\n\n" + render_tool(WEATHER_TOOL))
    assert render_tool(WEATHER_TOOL) == (
        "### get_weather\nGet the current weather for a city.\n"
        "Arguments (JSON Schema): " + json.dumps(WEATHER_TOOL.input_schema)
    )


def test_submit_tool_changes_the_finishing_instruction() -> None:
    text = build_system_message(None, [WEATHER_TOOL, SUBMIT_TOOL])
    assert text.startswith("# Tool protocol")
    assert f"call the `{SUBMIT_FINAL_ANSWER_TOOL}` tool" in text
    assert "Final Answer: <your final message>" not in text
    assert f"### {SUBMIT_FINAL_ANSWER_TOOL}" in text


# ---------------------------------------------------------------------- history rewriting
def test_history_is_rewritten_into_text_form() -> None:
    history = [
        Message(role="system", content="You are a weather assistant."),
        Message(role="user", content="Compare Paris and Tokyo."),
        # Recorded by this adapter earlier: the model's own text is reused verbatim.
        Message(role="assistant", content=ACTION_REPLY, tool_calls=[ToolCall(id="call_1_0", name="get_weather", arguments={"city": "Paris"})], provider_state={"react": {"text": ACTION_REPLY}}),
        Message(role="tool", tool_call_id="call_1_0", name="get_weather", content=PARIS_RESULT),
        # A protocol violation and the engine's PARSE_ERROR feedback.
        Message(role="assistant", content="Now Tokyo, I guess?", provider_state={"react": {"text": "Now Tokyo, I guess?"}}),
        Message(role="user", content='{"ok": false, "error": {"code": "PARSE_ERROR", "message": "..."}}'),
        # A turn recorded in native form (no provider_state): rendered into the protocol's text form.
        Message(role="assistant", content="Checking Tokyo.", tool_calls=[ToolCall(id="x1", name="get_weather", arguments={"city": "Tokyo"})]),
        Message(role="tool", tool_call_id="x1", name="get_weather", content='{"ok": true, "data": {"city": "Tokyo"}}'),
        # A final answer keeps its original text through provider_state.
        Message(role="assistant", content="Tokyo is warmer.", provider_state={"react": {"text": "Thought: done\nFinal Answer: Tokyo is warmer."}}),
        Message(role="user", content="Thanks. And Oslo?"),
    ]
    rewritten = rewrite_history(history, [WEATHER_TOOL])

    assert all(message.role != "tool" and message.tool_calls == [] and message.provider_state is None for message in rewritten)
    assert [(message.role, message.content) for message in rewritten[1:]] == [
        ("user", "Compare Paris and Tokyo."),
        ("assistant", ACTION_REPLY),
        ("user", f"Observation: {PARIS_RESULT}"),
        ("assistant", "Now Tokyo, I guess?"),
        ("user", '{"ok": false, "error": {"code": "PARSE_ERROR", "message": "..."}}'),
        ("assistant", 'Thought: Checking Tokyo.\nAction: get_weather\nAction Input: {"city": "Tokyo"}'),
        ("user", 'Observation: {"ok": true, "data": {"city": "Tokyo"}}'),
        ("assistant", "Thought: done\nFinal Answer: Tokyo is warmer."),
        ("user", "Thanks. And Oslo?"),
    ]
    assert rewritten[0].role == "system"
    assert rewritten[0].content == build_system_message("You are a weather assistant.", [WEATHER_TOOL])
    # The caller's history is left untouched.
    assert history[3].role == "tool" and history[2].tool_calls


def test_history_without_marker_reuses_protocol_text_and_merges_parallel_results() -> None:
    history = [
        Message(role="user", content="go"),
        # Reloaded from storage: no provider_state, but the content already is protocol text.
        Message(role="assistant", content=ACTION_REPLY, tool_calls=[ToolCall(id="c1", name="get_weather", arguments={"city": "Paris"})]),
        Message(role="tool", tool_call_id="c1", content="{}"),
        # A native turn with two calls and no text.
        Message(role="assistant", tool_calls=[ToolCall(id="c2", name="get_weather", arguments={"city": "Rome"}), ToolCall(id="c3", name="get_weather", arguments={"city": "Oslo"})]),
        Message(role="tool", tool_call_id="c2", content='{"n": 1}'),
        Message(role="tool", tool_call_id="c3", content=None),
    ]
    rewritten = rewrite_history(history, [WEATHER_TOOL])
    # No system message in the history: one is created to carry the protocol.
    assert rewritten[0].role == "system" and rewritten[0].content.startswith("# Tool protocol")
    assert [(message.role, message.content) for message in rewritten[1:]] == [
        ("user", "go"),
        ("assistant", ACTION_REPLY),
        ("user", "Observation: {}"),
        ("assistant", 'Action: get_weather\nAction Input: {"city": "Rome"}\nAction: get_weather\nAction Input: {"city": "Oslo"}'),
        ("user", 'Observation: {"n": 1}\nObservation: '),
    ]


# ---------------------------------------------------------------------- generate
async def test_action_reply_becomes_one_tool_call_and_no_tools_reach_the_model() -> None:
    inner = TextOnlyModel(ACTION_REPLY, reasoning="provider reasoning")
    adapter = ReActAdapter(inner)
    response = await adapter.generate(opening(), [WEATHER_TOOL], sampling())

    messages, tools, _ = inner.calls[0]
    assert tools == []
    assert messages[0].content == build_system_message(opening()[0].content, [WEATHER_TOOL])
    assert [message.role for message in messages] == ["system", "user"]

    message = response.message
    assert [(c.id, c.name, c.arguments, c.parse_error) for c in message.tool_calls] == [
        ("call_1_0", "get_weather", {"city": "Paris"}, None)
    ]
    # The reply is kept as written; the Thought is model output, never a reasoning summary.
    assert message.content == ACTION_REPLY
    assert message.reasoning_summary == "provider reasoning"
    assert message.provider_state == {"react": {"text": ACTION_REPLY}}
    assert response.protocol_error is None
    assert (response.usage.tokens_in, response.usage.tokens_out) == (40, 12)
    assert (response.provider_response_id, response.resolved_model, response.latency_ms, response.finish_reason) == ("resp-1", "text-only-v1", 3.5, "stop")


async def test_tool_call_ids_follow_the_turn_number() -> None:
    inner = TextOnlyModel(ACTION_REPLY, ACTION_REPLY)
    adapter = ReActAdapter(inner)
    messages = opening()
    first = (await adapter.generate(messages, [WEATHER_TOOL], sampling())).message
    messages += [first, Message(role="tool", tool_call_id=first.tool_calls[0].id, name="get_weather", content=PARIS_RESULT)]
    second = (await adapter.generate(messages, [WEATHER_TOOL], sampling())).message
    assert (first.tool_calls[0].id, second.tool_calls[0].id) == ("call_1_0", "call_2_0")
    # The second request shows the first exchange in text form.
    sent = inner.calls[1][0]
    assert [(m.role, m.content) for m in sent[2:]] == [("assistant", ACTION_REPLY), ("user", f"Observation: {PARIS_RESULT}")]


async def test_final_answer_reply_has_no_tool_call_and_only_the_answer_as_content() -> None:
    adapter = ReActAdapter(TextOnlyModel("Thought: all good\nFinal Answer: It is sunny in Paris."))
    response = await adapter.generate(opening(), [WEATHER_TOOL], sampling())
    assert response.message.tool_calls == []
    assert response.message.content == "It is sunny in Paris."
    assert response.protocol_error is None
    assert response.message.provider_state == {"react": {"text": "Thought: all good\nFinal Answer: It is sunny in Paris."}}


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("It is probably sunny.", "does not follow the tool protocol"),
        ("Action: get_weather\nAction Input: {city: Paris}", "not valid JSON"),
        ("Action: get_forecast\nAction Input: {}", "Unknown tool 'get_forecast'"),
        ('Action: get_weather\nAction Input: {"city": "Paris"}\nFinal Answer: sunny', "both an Action and a Final Answer"),
        (None, "reply was empty"),
    ],
)
async def test_protocol_violations_yield_no_tool_call_and_a_protocol_error(reply: str | None, expected: str) -> None:
    adapter = ReActAdapter(TextOnlyModel(reply))
    response = await adapter.generate(opening(), [WEATHER_TOOL], sampling())
    assert response.message.tool_calls == []
    assert response.protocol_error is not None and expected in response.protocol_error
    # The transcript keeps what the model actually wrote.
    assert response.message.content == (reply or None)


async def test_truncated_reply_is_explained() -> None:
    adapter = ReActAdapter(TextOnlyModel("Thought: I should", finish_reason="length"))
    response = await adapter.generate(opening(), [WEATHER_TOOL], sampling())
    assert response.protocol_error is not None
    assert response.protocol_error.endswith("The reply was cut off by the output token limit.")


async def test_self_written_observation_is_cut_from_the_transcript() -> None:
    reply = ACTION_REPLY + '\nObservation: {"ok": true, "data": {"temp_c": 99}}\nFinal Answer: 99 degrees'
    adapter = ReActAdapter(TextOnlyModel(reply))
    response = await adapter.generate(opening(), [WEATHER_TOOL], sampling())
    assert [c.name for c in response.message.tool_calls] == ["get_weather"]
    assert response.message.content == ACTION_REPLY
    assert "99" not in json.dumps(response.message.provider_state)


# ---------------------------------------------------------------------- adapter surface
async def test_adapter_surface() -> None:
    inner = TextOnlyModel()
    adapter = ReActAdapter(inner)
    assert isinstance(adapter, ModelAdapter)
    assert adapter.effective_tool_mode == "react"
    assert adapter.config is inner.config
    capabilities = adapter.capabilities()
    assert (capabilities.native_tool_calling, capabilities.parallel_tool_calls, capabilities.max_context, capabilities.reasoning_summaries) == (False, False, 4096, True)
    status = await adapter.test_connection()
    assert status.ok is True and status.details == {"provider": "fake", "effective_tool_mode": "react"}
    await adapter.aclose()
    assert inner.closed is True


# ---------------------------------------------------------------------- over real provider adapters
STOP_CASES = [
    ("openai", "gpt-4.1", ("openai", "chat_text"), lambda body: body["stop"]),
    ("openai_compatible", "local", ("openai_compatible", "chat_text"), lambda body: body["stop"]),
    ("ollama", "llama3.2:latest", ("ollama", "chat_text"), lambda body: body["options"]["stop"]),
    ("anthropic", "claude-sonnet-4-6", ("anthropic", "message_text"), lambda body: body["stop_sequences"]),
    ("gemini", "gemini-2.5-flash", ("gemini", "generate_text"), lambda body: body["generationConfig"]["stopSequences"]),
]


@pytest.mark.parametrize(("provider", "model", "reply", "stop_of"), STOP_CASES, ids=[case[0] for case in STOP_CASES])
async def test_wrapped_provider_gets_text_only_request_with_a_stop_sequence(provider, model, reply, stop_of) -> None:
    recorder = Recorder(fixture(*reply))
    adapter = ReActAdapter(create_adapter(model_config(provider, model), transport=recorder.transport))
    response = await adapter.generate(opening(), [WEATHER_TOOL], sampling())
    await adapter.aclose()

    body = recorder.body()
    assert stop_of(body) == [STOP_SEQUENCE]
    # Nothing tool-shaped is sent natively; the catalogue travels inside the system text.
    assert "tools" not in body
    assert "# Tool protocol" in json.dumps(body) and "### get_weather" in json.dumps(body)
    # "Pong" is not protocol text: reported, not raised.
    assert response.message.tool_calls == [] and response.protocol_error is not None


async def test_user_configured_stop_sequences_are_kept() -> None:
    recorder = Recorder(fixture("openai_compatible", "chat_text"))
    adapter = ReActAdapter(create_adapter(model_config("openai_compatible"), transport=recorder.transport))
    await adapter.generate(opening(), [WEATHER_TOOL], sampling(extra={"stop": ["<|eot|>"]}))
    await adapter.aclose()
    assert recorder.body()["stop"] == ["<|eot|>", STOP_SEQUENCE]


async def test_react_round_trip_over_the_openai_wire_format() -> None:
    def chat(text: str) -> dict:
        return {"id": "c", "model": "local", "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 9, "completion_tokens": 4}}

    recorder = Recorder(chat(ACTION_REPLY), chat("Final Answer: Sunny, 18 degrees."))
    adapter = ReActAdapter(create_adapter(model_config("openai_compatible", "local"), transport=recorder.transport))
    messages = opening()
    first = await adapter.generate(messages, [WEATHER_TOOL], sampling())
    messages += [first.message, Message(role="tool", tool_call_id="call_1_0", name="get_weather", content=PARIS_RESULT)]
    second = await adapter.generate(messages, [WEATHER_TOOL], sampling())
    await adapter.aclose()

    assert second.message.content == "Sunny, 18 degrees."
    sent = recorder.body()["messages"]
    assert [message["role"] for message in sent] == ["system", "user", "assistant", "user"]
    assert sent[2] == {"role": "assistant", "content": ACTION_REPLY}
    assert sent[3] == {"role": "user", "content": f"Observation: {PARIS_RESULT}"}
    # The system prompt (protocol + catalogue) is byte-identical on every request.
    assert recorder.body(0)["messages"][0] == sent[0]
