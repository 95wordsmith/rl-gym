"""Adapter factory: provider selection, configuration errors, native/ReAct resolution."""

from __future__ import annotations

import httpx
import pytest
from providers_support import API_KEY, Recorder, fixture, model_config
from rlgym_core import Message, ModelConfig, SamplingParams
from rlgym_core.tools import ToolSpec
from rlgym_providers import (
    AnthropicAdapter,
    CatalogueAdapter,
    FatalModelError,
    GeminiAdapter,
    HttpAdapter,
    ModelAdapter,
    ModelError,
    OllamaAdapter,
    OpenAIChatAdapter,
    ReActAdapter,
    ScriptedAdapter,
    TransientModelError,
    create_adapter,
    fit_to_tools,
    resolve_adapter,
    scripted_model_config,
)
from rlgym_providers import factory as factory_module
from rlgym_providers.common import CAPABILITY_PROBE_MAX_TOKENS, PROBE_TOOL

EXPECTED = {
    "ollama": (OllamaAdapter, "http://localhost:11434"),
    "openai": (OpenAIChatAdapter, "https://api.openai.com/v1"),
    "openai_compatible": (OpenAIChatAdapter, "http://compat.test/v1"),
    "anthropic": (AnthropicAdapter, "https://api.anthropic.com"),
    "gemini": (GeminiAdapter, "https://generativelanguage.googleapis.com"),
}


def unused_transport() -> httpx.MockTransport:
    return Recorder().transport


# ---------------------------------------------------------------------- create_adapter
@pytest.mark.parametrize("provider", sorted(EXPECTED))
async def test_provider_selection_and_common_surface(provider: str) -> None:
    adapter_type, endpoint = EXPECTED[provider]
    config = model_config(provider, "some-model")
    adapter = create_adapter(config, transport=unused_transport())

    assert type(adapter) is adapter_type
    assert isinstance(adapter, HttpAdapter) and isinstance(adapter, ModelAdapter)
    assert adapter.config is config
    assert adapter.endpoint == endpoint
    assert adapter.effective_tool_mode == "native"
    assert adapter.capabilities().native_tool_calling is True
    for name in ("generate", "capabilities", "test_connection", "aclose"):
        assert callable(getattr(adapter, name))
    assert repr(adapter) == f"{adapter_type.__name__}(model='some-model', endpoint='{endpoint}')"
    assert API_KEY not in repr(adapter)
    await adapter.aclose()


async def test_factory_can_be_called_without_a_transport() -> None:
    adapter = factory_module.create_adapter(model_config("ollama", "llama3.2:latest"))
    assert isinstance(adapter, OllamaAdapter)
    await adapter.aclose()


def test_existing_package_exports_keep_working() -> None:
    assert issubclass(FatalModelError, ModelError) and issubclass(TransientModelError, ModelError)
    assert callable(ScriptedAdapter) and scripted_model_config().provider == "scripted"


@pytest.mark.parametrize("provider", ["openai", "anthropic", "gemini"])
@pytest.mark.parametrize("api_key", [None, "", "   "])
def test_hosted_providers_require_an_api_key(provider: str, api_key: str | None) -> None:
    with pytest.raises(FatalModelError, match="API key") as raised:
        create_adapter(model_config(provider, api_key=api_key))
    assert raised.value.provider == provider and raised.value.transient is False


@pytest.mark.parametrize(
    ("provider", "header", "prefix"),
    [
        ("openai", "authorization", "Bearer "),
        ("openai_compatible", "authorization", "Bearer "),
        ("ollama", "authorization", "Bearer "),
        ("anthropic", "x-api-key", ""),
        ("gemini", "x-goog-api-key", ""),
    ],
)
async def test_api_key_pasted_with_whitespace_is_sent_clean_and_still_redacted(provider: str, header: str, prefix: str) -> None:
    recorder = Recorder((401, {"error": {"message": f"key {API_KEY} is not valid"}}))
    adapter = create_adapter(model_config(provider, api_key=f"  {API_KEY}\n"), transport=recorder.transport)
    with pytest.raises(FatalModelError) as raised:
        await adapter.generate([], [], SamplingParams())
    await adapter.aclose()
    assert recorder.requests[0].headers[header] == prefix + API_KEY
    assert API_KEY not in str(raised.value) and "key *** is not valid" in str(raised.value)


@pytest.mark.parametrize("endpoint", [None, "", "  "])
def test_openai_compatible_requires_an_endpoint(endpoint: str | None) -> None:
    with pytest.raises(FatalModelError, match="endpoint"):
        create_adapter(model_config("openai_compatible", endpoint=endpoint))


@pytest.mark.parametrize("endpoint", ["localhost:8000", "ftp://host/v1", "not a url", "http://"])
def test_malformed_endpoints_are_rejected_up_front(endpoint: str) -> None:
    with pytest.raises(FatalModelError, match="endpoint"):
        create_adapter(model_config("openai_compatible", endpoint=endpoint))
    with pytest.raises(FatalModelError, match="endpoint"):
        create_adapter(model_config("ollama", endpoint=endpoint))


def test_missing_model_identifier_is_rejected() -> None:
    with pytest.raises(FatalModelError, match="model identifier"):
        create_adapter(model_config("ollama", "  "))


def test_scripted_provider_is_not_created_by_the_factory() -> None:
    with pytest.raises(FatalModelError, match="ScriptedAdapter"):
        create_adapter(scripted_model_config())


def test_unknown_provider_is_rejected() -> None:
    config = ModelConfig.model_construct(provider="mystery", model_identifier="m", endpoint=None, api_key=None, tool_mode="auto")
    with pytest.raises(FatalModelError, match="unknown model provider 'mystery'"):
        create_adapter(config)


async def test_configuration_errors_from_resolve_are_model_errors_too() -> None:
    with pytest.raises(ModelError):
        await resolve_adapter(model_config("openai", api_key=None))


# ---------------------------------------------------------------------- resolve_adapter: explicit modes
@pytest.mark.parametrize("provider", sorted(EXPECTED))
async def test_native_mode_never_probes(provider: str) -> None:
    recorder = Recorder()
    adapter = await resolve_adapter(model_config(provider, tool_mode="native"), transport=recorder.transport)
    assert type(adapter) is EXPECTED[provider][0] and adapter.effective_tool_mode == "native"
    assert recorder.requests == []
    await adapter.aclose()


@pytest.mark.parametrize("provider", sorted(EXPECTED))
async def test_react_mode_wraps_without_probing(provider: str) -> None:
    recorder = Recorder()
    config = model_config(provider, tool_mode="react")
    adapter = await resolve_adapter(config, transport=recorder.transport)
    assert isinstance(adapter, ReActAdapter) and isinstance(adapter, ModelAdapter)
    assert type(adapter.inner) is EXPECTED[provider][0]
    assert adapter.effective_tool_mode == "react" and adapter.config is config
    assert adapter.capabilities().native_tool_calling is False
    assert recorder.requests == []
    await adapter.aclose()


# ---------------------------------------------------------------------- resolve_adapter: auto
@pytest.mark.parametrize("provider", ["openai", "anthropic", "gemini"])
async def test_auto_is_native_for_hosted_apis_without_a_request(provider: str) -> None:
    recorder = Recorder()
    adapter = await resolve_adapter(model_config(provider), transport=recorder.transport)
    assert adapter.effective_tool_mode == "native" and recorder.requests == []
    await adapter.aclose()


async def test_auto_keeps_native_for_an_ollama_model_with_the_tools_capability() -> None:
    recorder = Recorder(fixture("ollama", "show_llama3.2"))
    adapter = await resolve_adapter(model_config("ollama", "llama3.2:latest"), transport=recorder.transport)
    assert isinstance(adapter, OllamaAdapter) and adapter.effective_tool_mode == "native"
    # One metadata request, no tokens generated.
    assert recorder.paths() == ["/api/show"]
    await adapter.aclose()


async def test_auto_selects_react_for_an_ollama_model_without_the_tools_capability() -> None:
    recorder = Recorder(fixture("ollama", "show_without_tools"))
    adapter = await resolve_adapter(model_config("ollama", "text-only-model"), transport=recorder.transport)
    assert isinstance(adapter, ReActAdapter) and isinstance(adapter.inner, OllamaAdapter)
    assert adapter.effective_tool_mode == "react"
    assert recorder.paths() == ["/api/show"]
    await adapter.aclose()


async def test_auto_fails_clearly_for_a_missing_ollama_model_and_closes_the_client() -> None:
    recorder = Recorder((404, fixture("ollama", "show_unknown_model")))
    closed: list[bool] = []
    original = OllamaAdapter.aclose

    async def tracking_aclose(self: OllamaAdapter) -> None:
        closed.append(True)
        await original(self)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(OllamaAdapter, "aclose", tracking_aclose)
        with pytest.raises(FatalModelError, match="model 'does-not-exist:latest' not found"):
            await resolve_adapter(model_config("ollama", "does-not-exist:latest"), transport=recorder.transport)
    assert closed == [True]


async def test_auto_propagates_an_unreachable_ollama_server_as_transient() -> None:
    recorder = Recorder(httpx.ConnectError("All connection attempts failed"))
    with pytest.raises(TransientModelError, match="could not reach ollama"):
        await resolve_adapter(model_config("ollama", "llama3.2:latest"), transport=recorder.transport)


async def test_auto_probes_an_openai_compatible_endpoint_once_with_a_tool() -> None:
    recorder = Recorder(fixture("openai_compatible", "chat_text"))
    adapter = await resolve_adapter(model_config("openai_compatible", "local-model"), transport=recorder.transport)
    assert isinstance(adapter, OpenAIChatAdapter) and adapter.effective_tool_mode == "native"
    assert len(recorder.requests) == 1
    body = recorder.body()
    assert body["tools"][0]["function"]["name"] == PROBE_TOOL.name
    assert body["max_tokens"] == CAPABILITY_PROBE_MAX_TOKENS
    # The answer is cached on the adapter.
    assert await adapter.supports_native_tools() is True and len(recorder.requests) == 1
    await adapter.aclose()


@pytest.mark.parametrize("rejection_status", [400, 404, 422, 500, 501])
async def test_auto_selects_react_when_an_openai_compatible_endpoint_rejects_tools(rejection_status: int) -> None:
    recorder = Recorder(
        (rejection_status, fixture("openai_compatible", "error_tools_unsupported")),
        fixture("openai_compatible", "chat_text"),
    )
    adapter = await resolve_adapter(model_config("openai_compatible", "local-model"), transport=recorder.transport)
    assert isinstance(adapter, ReActAdapter) and adapter.effective_tool_mode == "react"
    assert "tools" in recorder.body(0) and "tools" not in recorder.body(1)
    await adapter.aclose()


async def test_auto_reports_the_real_error_when_the_endpoint_fails_with_and_without_tools() -> None:
    payload = fixture("openai_compatible", "error_unknown_model")
    recorder = Recorder((404, payload), (404, payload))
    with pytest.raises(FatalModelError, match="model 'does-not-exist:latest' not found"):
        await resolve_adapter(model_config("openai_compatible", "does-not-exist:latest"), transport=recorder.transport)
    assert len(recorder.requests) == 2


@pytest.mark.parametrize(
    ("reply", "error_type"),
    [((401, {"error": {"message": "bad key", "type": "invalid_request_error"}}), FatalModelError), ((429, {"error": {"message": "slow down"}}), TransientModelError)],
    ids=["401", "429"],
)
async def test_auto_does_not_mistake_auth_or_rate_limit_errors_for_missing_tool_support(reply, error_type) -> None:
    recorder = Recorder(reply)
    with pytest.raises(error_type):
        await resolve_adapter(model_config("openai_compatible", "local-model", api_key=API_KEY), transport=recorder.transport)
    assert len(recorder.requests) == 1


# ---------------------------------------------------------------------- more tools than a provider accepts
def test_only_openai_states_a_tool_limit() -> None:
    limits = {provider: create_adapter(model_config(provider), transport=unused_transport()).native_tool_limit for provider in sorted(EXPECTED)}
    assert limits == {"anthropic": None, "gemini": None, "ollama": None, "openai": 128, "openai_compatible": None}


async def test_too_many_tools_are_called_through_one_native_function() -> None:
    for mode in ("auto", "native"):
        adapter = await resolve_adapter(model_config("openai", tool_mode=mode), transport=unused_transport())
        assert fit_to_tools(adapter, 128) is adapter
        fitted = fit_to_tools(adapter, 257)
        assert isinstance(fitted, CatalogueAdapter) and fitted.inner is adapter and fitted.effective_tool_mode == "native"
        assert "257 tools" in fitted.tool_mode_note and "at most 128" in fitted.tool_mode_note and "call_tool" in fitted.tool_mode_note
        assert fit_to_tools(fitted, 257) is fitted
        await fitted.aclose()
    react = await resolve_adapter(model_config("openai", tool_mode="react"), transport=unused_transport())
    assert fit_to_tools(react, 257) is react  # the text protocol has no such limit
    await react.aclose()


def _tools(count: int) -> list[ToolSpec]:
    schema = {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}
    return [ToolSpec(name=f"tool_{index}", description=f"Tool number {index}.", input_schema=schema) for index in range(count)]


async def test_the_one_function_carries_every_tool_and_the_history_shows_the_provider_its_own_calls() -> None:
    wrapped = '{"name": "tool_150", "arguments": {"city": "Paris"}}'
    first_reply = {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
        {"id": "call_a", "type": "function", "function": {"name": "call_tool", "arguments": wrapped}},
        {"id": "call_b", "type": "function", "function": {"name": "call_tool", "arguments": '{"name": "tool_3", "city": "Rome"}'}},
        {"id": "call_c", "type": "function", "function": {"name": "call_tool", "arguments": '{"arguments": {}}'}},
        {"id": "call_d", "type": "function", "function": {"name": "call_tool", "arguments": '{"name": "tool_4", "arguments": "{\\"city\\": \\"Oslo\\"}"}'}},
        {"id": "call_e", "type": "function", "function": {"name": "call_tool", "arguments": '{"name": "tool_5", "arguments": [1]}'}},
    ]}, "finish_reason": "tool_calls"}]}
    recorder = Recorder(first_reply, {"choices": [{"message": {"role": "assistant", "content": "Done."}, "finish_reason": "stop"}]})
    tools = _tools(200)
    adapter = fit_to_tools(await resolve_adapter(model_config("openai"), transport=recorder.transport), len(tools))
    history = [Message(role="system", content="Be brief."), Message(role="user", content="Weather?")]
    first = await adapter.generate(history, tools, SamplingParams())

    sent = recorder.body(0)
    assert [tool["function"]["name"] for tool in sent["tools"]] == ["call_tool"]
    assert sent["tools"][0]["function"]["parameters"]["properties"]["name"]["enum"] == [tool.name for tool in tools]
    system = sent["messages"][0]["content"]
    assert system.startswith("Be brief.") and "### tool_199" in system and "`call_tool`" in system

    calls = first.message.tool_calls
    assert [(call.id, call.name, call.arguments) for call in calls[:2]] == [("call_a", "tool_150", {"city": "Paris"}), ("call_b", "tool_3", {"city": "Rome"})]
    assert calls[2].parse_error and '"name"' in calls[2].parse_error
    assert (calls[3].name, calls[3].arguments, calls[3].parse_error) == ("tool_4", {"city": "Oslo"}, None)
    assert calls[4].name == "tool_5" and "one JSON object" in calls[4].parse_error

    history += [first.message, *[Message(role="tool", tool_call_id=call.id, content="{}") for call in calls]]
    second = await adapter.generate(history, tools, SamplingParams())
    assert second.message.content == "Done." and not second.message.tool_calls
    replayed = recorder.body(1)["messages"][2]["tool_calls"]
    assert {call["function"]["name"] for call in replayed} == {"call_tool"}
    assert replayed[0]["function"]["arguments"] == wrapped  # byte for byte what the provider wrote
    await adapter.aclose()


async def test_providers_without_a_stated_limit_are_left_alone() -> None:
    for provider in ("anthropic", "gemini", "openai_compatible"):
        adapter = await resolve_adapter(model_config(provider, tool_mode="native"), transport=unused_transport())
        assert fit_to_tools(adapter, 5000) is adapter
        await adapter.aclose()
    scripted = ScriptedAdapter(scripted_model_config(), [])
    assert fit_to_tools(scripted, 5000) is scripted

