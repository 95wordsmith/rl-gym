"""Error mapping is identical for every provider adapter, and no error ever shows the API key."""

from __future__ import annotations

import httpx
import pytest
from providers_support import API_KEY, WEATHER_TOOL, Recorder, fixture, model_config, opening, sampling
from rlgym_providers import FatalModelError, ModelError, TransientModelError, create_adapter

MODELS = {
    "openai": "gpt-4.1",
    "openai_compatible": "local-model",
    "anthropic": "claude-sonnet-4-6",
    "gemini": "gemini-2.5-flash",
    "ollama": "llama3.2:latest",
}
PROVIDERS = sorted(MODELS)

#: provider -> {status: (fixture provider directory, fixture name, text expected in the message)}
ERROR_FIXTURES = {
    "openai": {
        400: ("openai", "error_400_invalid_request", "Invalid schema for function"),
        401: ("openai", "error_401_invalid_api_key", "invalid_api_key"),
        404: ("openai", "error_404_model_not_found", "model_not_found"),
        429: ("openai", "error_429_rate_limit", "Rate limit reached"),
        500: ("openai", "error_500_server_error", "The server had an error"),
    },
    "openai_compatible": {
        400: ("openai_compatible", "error_tools_unsupported", "does not support tools"),
        401: ("openai", "error_401_invalid_api_key", "Incorrect API key"),
        404: ("openai_compatible", "error_unknown_model", "model 'does-not-exist:latest' not found"),
        429: ("openai", "error_429_rate_limit", "rate_limit_exceeded"),
        500: ("openai", "error_500_server_error", "server_error"),
    },
    "anthropic": {
        400: ("anthropic", "error_400_invalid_request", "invalid_request_error"),
        401: ("anthropic", "error_401_authentication", "invalid x-api-key"),
        404: ("anthropic", "error_404_not_found", "not_found_error"),
        429: ("anthropic", "error_429_rate_limit", "rate_limit_error"),
        500: ("anthropic", "error_500_api_error", "Internal server error"),
        529: ("anthropic", "error_529_overloaded", "overloaded_error"),
    },
    "gemini": {
        400: ("gemini", "error_400_invalid_argument", "INVALID_ARGUMENT"),
        401: ("gemini", "error_400_api_key_invalid", "API key not valid"),
        404: ("gemini", "error_404_model_not_found", "NOT_FOUND"),
        429: ("gemini", "error_429_resource_exhausted", "RESOURCE_EXHAUSTED"),
        500: ("gemini", "error_500_internal", "INTERNAL"),
    },
    "ollama": {
        400: ("ollama", "error_think_unsupported", "does not support thinking"),
        401: ("ollama", "error_bad_request", "cannot unmarshal"),
        404: ("ollama", "error_unknown_model", "model 'does-not-exist:latest' not found"),
        429: ("ollama", "error_bad_request", "cannot unmarshal"),
        500: ("ollama", "error_bad_request", "cannot unmarshal"),
    },
}
STATUS_CASES = [(provider, status) for provider in PROVIDERS for status in sorted(ERROR_FIXTURES[provider])]


def adapter_for(provider: str, recorder: Recorder):
    # Every adapter gets the key so that leaking it would be detectable for all of them.
    return create_adapter(model_config(provider, MODELS[provider], api_key=API_KEY), transport=recorder.transport)


@pytest.mark.parametrize(("provider", "status"), STATUS_CASES)
async def test_http_status_maps_to_transient_or_fatal(provider: str, status: int) -> None:
    directory, name, expected_text = ERROR_FIXTURES[provider][status]
    recorder = Recorder((status, fixture(directory, name)))
    adapter = adapter_for(provider, recorder)
    with pytest.raises(ModelError) as raised:
        await adapter.generate(opening(), [WEATHER_TOOL], sampling())
    await adapter.aclose()

    error = raised.value
    expected_type = TransientModelError if status in (429, 500, 529) else FatalModelError
    assert type(error) is expected_type
    assert error.transient is (expected_type is TransientModelError)
    assert error.status_code == status
    assert error.provider == provider
    assert f"HTTP {status}" in str(error)
    assert expected_text in str(error)
    assert API_KEY not in str(error) and API_KEY not in repr(error.details)
    # One request: provider errors are never retried inside the adapter (the agent loop decides).
    assert len(recorder.requests) == 1


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize("failure", [httpx.ReadTimeout("timed out"), httpx.ConnectTimeout("timed out")], ids=["read", "connect"])
async def test_timeouts_are_transient(provider: str, failure: Exception) -> None:
    adapter = adapter_for(provider, Recorder(failure))
    with pytest.raises(TransientModelError) as raised:
        await adapter.generate(opening(), [WEATHER_TOOL], sampling(timeout_seconds=12))
    await adapter.aclose()
    assert "timed out after 12s" in str(raised.value)
    assert raised.value.status_code is None and raised.value.provider == provider


@pytest.mark.parametrize("provider", PROVIDERS)
async def test_connection_errors_are_transient(provider: str) -> None:
    adapter = adapter_for(provider, Recorder(httpx.ConnectError("All connection attempts failed")))
    with pytest.raises(TransientModelError) as raised:
        await adapter.generate(opening(), [WEATHER_TOOL], sampling())
    await adapter.aclose()
    assert f"could not reach {provider}" in str(raised.value)
    assert API_KEY not in str(raised.value)


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize("status", [400, 401, 404, 429, 500])
async def test_api_key_echoed_by_the_provider_is_redacted(provider: str, status: int) -> None:
    echo = f"Rejected credential {API_KEY} (sent as Bearer {API_KEY}) for https://host.test/v1?key={API_KEY}"
    bodies = {
        "ollama": {"error": echo},
        "anthropic": {"type": "error", "error": {"type": "authentication_error", "message": echo}},
        "gemini": {"error": {"code": status, "message": echo, "status": "PERMISSION_DENIED"}},
    }
    body = bodies.get(provider, {"error": {"message": echo, "type": "invalid_request_error", "param": API_KEY, "code": None}})
    adapter = adapter_for(provider, Recorder((status, body)))
    with pytest.raises(ModelError) as raised:
        await adapter.generate(opening(), [WEATHER_TOOL], sampling())
    await adapter.aclose()

    error = raised.value
    assert "Rejected credential ***" in str(error)
    for rendering in (str(error), repr(error), repr(error.details), repr(error.args)):
        assert API_KEY not in rendering
    assert API_KEY not in repr(adapter) and API_KEY not in repr(adapter.config)


@pytest.mark.parametrize("provider", PROVIDERS)
async def test_non_json_success_body_is_fatal(provider: str) -> None:
    adapter = adapter_for(provider, Recorder((200, "<html><body>It works!</body></html>")))
    with pytest.raises(FatalModelError, match="non-JSON body"):
        await adapter.generate(opening(), [WEATHER_TOOL], sampling())
    await adapter.aclose()
