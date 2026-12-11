"""The shared HTTP helper: error mapping, secret redaction, timeouts, latency."""

from __future__ import annotations

import asyncio

import httpx
import pytest
from providers_support import API_KEY, Recorder
from rlgym_providers import FatalModelError, HttpClient, TransientModelError, redact
from rlgym_providers.http import REDACTED, describe_error_body


def client(recorder: Recorder, **overrides) -> HttpClient:
    values = {
        "provider": "testprovider",
        "base_url": "https://api.example.test/v1/",
        "headers": {"Authorization": f"Bearer {API_KEY}"},
        "secrets": [API_KEY],
        "transport": recorder.transport,
    }
    values.update(overrides)
    return HttpClient(**values)


# ---------------------------------------------------------------------- redaction
def test_redact_masks_configured_secrets_and_credential_shapes() -> None:
    text = (
        f"key {API_KEY} sent as Authorization: Bearer abcdefgh12345678 to "
        "https://user:hunter2@host.test/v1?api_key=querysecret123&x=1 and https://h.test/p?key=AIzaSyExample"
    )
    cleaned = redact(text, [API_KEY])
    for secret in (API_KEY, "abcdefgh12345678", "hunter2", "querysecret123", "AIzaSyExample"):
        assert secret not in cleaned
    assert cleaned.count(REDACTED) == 5
    assert "x=1" in cleaned


def test_redact_leaves_placeholder_secrets_alone() -> None:
    assert redact("x marks the spot - no key", ["x", "-", None, ""]) == "x marks the spot - no key"


@pytest.mark.parametrize(
    ("payload", "message", "details"),
    [
        (
            {"error": {"message": "bad tools", "type": "invalid_request_error", "param": "tools", "code": "invalid_value"}},
            "bad tools",
            {"error_type": "invalid_request_error", "error_code": "invalid_value", "param": "tools"},
        ),
        ({"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}, "Overloaded", {"error_type": "overloaded_error"}),
        (
            {"error": {"code": 400, "message": "API key not valid.", "status": "INVALID_ARGUMENT", "details": [{"reason": "API_KEY_INVALID"}]}},
            "API key not valid.",
            {"error_type": "INVALID_ARGUMENT", "error_reason": "API_KEY_INVALID"},
        ),
        ({"error": "model 'x' not found"}, "model 'x' not found", {}),
        ({"detail": "Not authenticated"}, "Not authenticated", {}),
        ({"detail": [{"loc": ["body", "seed"], "msg": "Extra inputs are not permitted"}]}, "body.seed: Extra inputs are not permitted", {}),
        ({"message": "plain message"}, "plain message", {}),
        (["unexpected"], "", {}),
        ("text", "", {}),
    ],
)
def test_describe_error_body_understands_every_provider_shape(payload, message, details) -> None:
    assert describe_error_body(payload) == (message, details)


# ---------------------------------------------------------------------- success path
async def test_post_json_sends_json_with_merged_headers_and_measures_latency() -> None:
    recorder = Recorder({"ok": True})
    http = client(recorder)
    result = await http.post_json("chat", {"text": "héllo", "n": 1}, timeout=5, headers={"X-Extra": "1"})
    await http.aclose()

    request = recorder.requests[0]
    assert (request.method, str(request.url)) == ("POST", "https://api.example.test/v1/chat")
    assert request.headers["authorization"] == f"Bearer {API_KEY}"
    assert request.headers["x-extra"] == "1"
    assert request.headers["content-type"] == "application/json"
    assert request.content == '{"text":"héllo","n":1}'.encode()
    assert result.data == {"ok": True}
    assert result.status_code == 200
    assert result.latency_ms >= 0


async def test_get_json_sends_no_body() -> None:
    recorder = Recorder({"models": []})
    http = client(recorder)
    result = await http.get_json("/models")
    await http.aclose()
    assert recorder.requests[0].method == "GET"
    assert recorder.requests[0].content == b""
    assert result.data == {"models": []}


# ---------------------------------------------------------------------- status mapping
@pytest.mark.parametrize("status", [408, 409, 425, 429, 500, 502, 503, 504, 529])
async def test_retryable_statuses_raise_transient_errors(status: int) -> None:
    http = client(Recorder((status, {"error": {"message": "try later"}})))
    with pytest.raises(TransientModelError) as raised:
        await http.post_json("chat", {})
    await http.aclose()
    assert raised.value.status_code == status
    assert raised.value.transient is True
    assert raised.value.provider == "testprovider"
    assert "try later" in str(raised.value)


@pytest.mark.parametrize("status", [400, 401, 403, 404, 413, 422])
async def test_other_client_errors_raise_fatal_errors(status: int) -> None:
    http = client(Recorder((status, {"error": {"message": "nope", "type": "invalid_request_error", "param": "model", "code": "model_not_found"}})))
    with pytest.raises(FatalModelError) as raised:
        await http.post_json("chat", {})
    await http.aclose()
    error = raised.value
    assert (error.status_code, error.transient) == (status, False)
    assert f"HTTP {status}" in str(error) and "nope" in str(error) and "model_not_found" in str(error)
    assert error.details == {"error_type": "invalid_request_error", "error_code": "model_not_found", "param": "model"}


async def test_retry_after_header_is_kept_in_details() -> None:
    reply = lambda request: httpx.Response(429, json={"error": "slow down"}, headers={"retry-after": "12"})  # noqa: E731
    http = client(Recorder(reply))
    with pytest.raises(TransientModelError) as raised:
        await http.post_json("chat", {})
    await http.aclose()
    assert raised.value.details["retry_after"] == "12"


async def test_html_error_pages_are_reduced_to_text() -> None:
    http = client(Recorder((502, "<html><body><h1>Bad Gateway</h1><p>upstream down</p></body></html>")))
    with pytest.raises(TransientModelError) as raised:
        await http.post_json("chat", {})
    await http.aclose()
    assert "Bad Gateway" in str(raised.value) and "<h1>" not in str(raised.value)


# ---------------------------------------------------------------------- transport failures
async def test_slow_response_hits_the_per_call_timeout() -> None:
    async def slow(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(5)
        return httpx.Response(200, json={})

    http = HttpClient(provider="testprovider", base_url="https://api.example.test", transport=httpx.MockTransport(slow))
    with pytest.raises(TransientModelError) as raised:
        await http.post_json("chat", {}, timeout=0.05)
    await http.aclose()
    assert "timed out after 0.05s" in str(raised.value)
    assert raised.value.status_code is None


@pytest.mark.parametrize(
    "failure",
    [httpx.ReadTimeout("read timed out"), httpx.ConnectTimeout("connect timed out"), httpx.PoolTimeout("pool exhausted")],
)
async def test_httpx_timeouts_are_transient(failure: Exception) -> None:
    http = client(Recorder(failure))
    with pytest.raises(TransientModelError, match="timed out"):
        await http.post_json("chat", {})
    await http.aclose()


@pytest.mark.parametrize(
    "failure",
    [httpx.ConnectError("All connection attempts failed"), httpx.ReadError("connection reset"), httpx.RemoteProtocolError("peer closed connection")],
)
async def test_connection_failures_are_transient(failure: Exception) -> None:
    http = client(Recorder(failure))
    with pytest.raises(TransientModelError) as raised:
        await http.post_json("chat", {})
    await http.aclose()
    assert "could not reach testprovider at https://api.example.test/v1" in str(raised.value)
    assert type(failure).__name__ in str(raised.value)


async def test_unusable_endpoint_is_fatal() -> None:
    http = HttpClient(provider="testprovider", base_url="ftp://files.example.test")
    with pytest.raises(FatalModelError, match="could not be sent"):
        await http.post_json("chat", {})
    await http.aclose()


async def test_unserialisable_body_is_fatal_and_sends_nothing() -> None:
    recorder = Recorder()
    http = client(recorder)
    with pytest.raises(FatalModelError, match="could not be encoded as JSON"):
        await http.post_json("chat", {"value": object()})
    await http.aclose()
    assert recorder.requests == []


async def test_non_json_success_body_is_fatal() -> None:
    http = client(Recorder((200, "<html>Welcome to nginx</html>")))
    with pytest.raises(FatalModelError) as raised:
        await http.post_json("chat", {})
    await http.aclose()
    assert "non-JSON body" in str(raised.value) and "Welcome to nginx" in str(raised.value)


async def test_redirects_are_not_followed() -> None:
    reply = lambda request: httpx.Response(302, headers={"location": "https://elsewhere.test/login"})  # noqa: E731
    http = client(Recorder(reply))
    with pytest.raises(FatalModelError, match="redirect"):
        await http.post_json("chat", {})
    await http.aclose()


# ---------------------------------------------------------------------- secrets
async def test_api_key_never_appears_in_errors_or_reprs() -> None:
    echo = {"error": {"message": f"Incorrect API key provided: {API_KEY}. Header was Bearer {API_KEY}", "param": API_KEY}}
    http = client(Recorder((401, echo), httpx.ConnectError(f"cannot connect with {API_KEY}")))
    with pytest.raises(FatalModelError) as fatal:
        await http.post_json("chat", {})
    with pytest.raises(TransientModelError) as transient:
        await http.post_json("chat", {})
    await http.aclose()

    for error in (fatal.value, transient.value):
        assert API_KEY not in str(error)
        assert API_KEY not in repr(error)
        assert API_KEY not in repr(error.details)
        # No chained httpx exception (it could carry the request headers) is ever shown.
        assert error.__cause__ is None
        assert error.__context__ is None or error.__suppress_context__ is True
    assert REDACTED in str(fatal.value)
    assert API_KEY not in repr(http)


async def test_endpoint_credentials_are_masked_in_messages() -> None:
    http = HttpClient(
        provider="testprovider",
        base_url="https://user:pa55word@proxy.example.test/v1",
        transport=Recorder(httpx.ConnectError("refused")).transport,
    )
    with pytest.raises(TransientModelError) as raised:
        await http.get_json("models")
    await http.aclose()
    assert "pa55word" not in str(raised.value)
    assert "pa55word" not in repr(http)
