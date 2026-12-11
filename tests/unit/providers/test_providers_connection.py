"""``test_connection()``: one minimal real request with a trivial tool, a helpful verdict, never raises.

(The Ollama-specific flow with ``/api/show`` is covered in ``test_providers_ollama.py``.)
"""

from __future__ import annotations

import httpx
import pytest
from providers_support import API_KEY, Recorder, fixture, model_config
from rlgym_core import ConnectionStatus
from rlgym_providers import create_adapter
from rlgym_providers.common import PROBE_MAX_TOKENS, PROBE_TOOL, PROBE_USER

HOSTED = {
    "openai": ("gpt-4.1", "openai", "chat_single_tool_call", "chat_text", "error_401_invalid_api_key", "error_404_model_not_found"),
    "anthropic": ("claude-sonnet-4-6", "anthropic", "message_single_tool_use", "message_text", "error_401_authentication", "error_404_not_found"),
    "gemini": ("gemini-2.5-flash", "gemini", "generate_single_function_call", "generate_text", "error_400_api_key_invalid", "error_404_model_not_found"),
}


def build(provider: str, recorder: Recorder, **overrides):
    model = HOSTED[provider][0] if provider in HOSTED else "local-model"
    return create_adapter(model_config(provider, model, **overrides), transport=recorder.transport)


def assert_secret_free(status: ConnectionStatus) -> None:
    assert API_KEY not in status.model_dump_json()


@pytest.mark.parametrize("provider", sorted(HOSTED))
async def test_successful_probe_with_an_emitted_tool_call(provider: str) -> None:
    _, directory, tool_call, _, _, _ = HOSTED[provider]
    recorder = Recorder(fixture(directory, tool_call))
    adapter = build(provider, recorder, temperature=0.3, extra_params={})
    status = await adapter.test_connection()
    await adapter.aclose()

    assert len(recorder.requests) == 1
    body = recorder.body()
    # A tiny prompt, a small token limit and exactly one trivial tool.
    assert PROBE_USER in str(body) and PROBE_TOOL.name in str(body)
    assert str(PROBE_MAX_TOKENS) in str(body)
    assert status.ok is True and status.native_tool_calling is True
    assert status.latency_ms is not None and status.latency_ms >= 0
    assert status.resolved_model
    assert "native tool calling works" in status.message
    assert status.details["tools_accepted"] is True and status.details["tool_call_emitted"] is True
    assert status.details["provider"] == provider and status.details["tool_mode"] == "auto"
    assert_secret_free(status)


@pytest.mark.parametrize("provider", sorted(HOSTED))
async def test_accepted_tool_without_a_call_still_counts_as_native_for_hosted_apis(provider: str) -> None:
    _, directory, _, text, _, _ = HOSTED[provider]
    adapter = build(provider, Recorder(fixture(directory, text)))
    status = await adapter.test_connection()
    await adapter.aclose()
    assert status.ok is True and status.native_tool_calling is True
    assert status.details["tool_call_emitted"] is False
    assert "did not call the probe tool" in status.message


@pytest.mark.parametrize("provider", sorted(HOSTED))
async def test_rejected_credentials_are_explained_without_leaking_the_key(provider: str) -> None:
    _, directory, _, _, auth_error, _ = HOSTED[provider]
    status_code = 400 if provider == "gemini" else 401
    recorder = Recorder((status_code, fixture(directory, auth_error)))
    adapter = build(provider, recorder)
    status = await adapter.test_connection()
    await adapter.aclose()

    assert status.ok is False and status.native_tool_calling is None
    assert "check the API key" in status.message
    assert status.details["status_code"] == status_code and status.details["transient"] is False
    assert_secret_free(status)
    # Authentication failures are final: no second request without tools (Gemini reports them as HTTP 400).
    assert len(recorder.requests) == 1


@pytest.mark.parametrize("provider", sorted(HOSTED))
async def test_unknown_model_is_reported_with_the_first_error(provider: str) -> None:
    model, directory, _, _, _, not_found = HOSTED[provider]
    payload = fixture(directory, not_found)
    recorder = Recorder((404, payload), (404, payload))
    adapter = build(provider, recorder)
    status = await adapter.test_connection()
    await adapter.aclose()

    assert status.ok is False
    assert "HTTP 404" in status.message and repr(model) in status.message
    # The request is repeated once without the tool to rule out a tools-only rejection.
    assert len(recorder.requests) == 2


@pytest.mark.parametrize("provider", [*sorted(HOSTED), "openai_compatible"])
async def test_unreachable_endpoint_never_raises(provider: str) -> None:
    adapter = build(provider, Recorder(httpx.ConnectError("All connection attempts failed")))
    status = await adapter.test_connection()
    await adapter.aclose()
    assert status.ok is False and status.latency_ms is None
    assert f"could not reach {provider}" in status.message
    assert "server is running" in status.message
    assert_secret_free(status)


async def test_unexpected_exception_is_contained() -> None:
    adapter = build("openai", Recorder(RuntimeError(f"boom with {API_KEY}")))
    status = await adapter.test_connection()
    await adapter.aclose()
    assert status.ok is False
    assert "RuntimeError" in status.message
    assert_secret_free(status)


async def test_ignored_sampling_parameters_are_listed() -> None:
    adapter = build("anthropic", Recorder(fixture("anthropic", "message_single_tool_use")), temperature=0.0)
    status = await adapter.test_connection()
    await adapter.aclose()
    assert status.ok is True
    assert "Not sent to the provider: temperature" in status.message
    assert list(status.details["ignored_params"]) == ["temperature"]


# ---------------------------------------------------------------------- OpenAI-compatible verdicts
async def test_compatible_endpoint_that_emits_a_tool_call_is_native() -> None:
    recorder = Recorder(fixture("openai_compatible", "chat_single_tool_call"))
    adapter = build("openai_compatible", recorder)
    status = await adapter.test_connection()
    await adapter.aclose()
    assert recorder.body()["max_tokens"] == PROBE_MAX_TOKENS
    assert status.ok is True and status.native_tool_calling is True
    assert status.resolved_model == "llama3.2:latest"
    assert adapter.capabilities().native_tool_calling is True


async def test_compatible_endpoint_that_accepts_tools_but_answers_in_text_is_unverified() -> None:
    adapter = build("openai_compatible", Recorder(fixture("openai_compatible", "chat_text")))
    status = await adapter.test_connection()
    await adapter.aclose()
    assert status.ok is True
    # The server may have ignored the tool definition: neither confirmed nor ruled out.
    assert status.native_tool_calling is None
    assert status.details["tools_accepted"] is True and status.details["tool_call_emitted"] is False


@pytest.mark.parametrize("rejection_status", [400, 404, 500])
async def test_compatible_endpoint_that_rejects_tools_is_not_native(rejection_status: int) -> None:
    recorder = Recorder(
        (rejection_status, fixture("openai_compatible", "error_tools_unsupported")),
        fixture("openai_compatible", "chat_text"),
    )
    adapter = build("openai_compatible", recorder)
    status = await adapter.test_connection()
    await adapter.aclose()

    assert "tools" in recorder.body(0) and "tools" not in recorder.body(1)
    assert status.ok is True and status.native_tool_calling is False
    assert status.details["tools_accepted"] is False
    assert "does not support tools" in status.details["tools_rejection"]
    assert "ReAct" in status.message
    assert adapter.capabilities().native_tool_calling is False


async def test_rate_limited_probe_is_reported_not_retried() -> None:
    recorder = Recorder((429, fixture("openai", "error_429_rate_limit")))
    adapter = build("openai_compatible", recorder)
    status = await adapter.test_connection()
    await adapter.aclose()
    assert status.ok is False and len(recorder.requests) == 1
    assert "rate limiting" in status.message
    assert status.details["transient"] is True
