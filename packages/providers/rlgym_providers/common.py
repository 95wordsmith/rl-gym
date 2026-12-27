"""Building blocks shared by the HTTP provider adapters.

* :class:`HttpAdapter` - constructor plumbing, ``aclose()`` and the ``test_connection()`` skeleton that
  every provider adapter inherits. A connection test is one minimal *real* request (tiny prompt,
  small token limit, one trivial tool) and never raises.
* :func:`probe_tools` - that minimal request. When the provider rejects it, it is repeated once
  without the tool to tell "this endpoint does not accept tool definitions" apart from "this
  configuration does not work at all".
* Small pure helpers: generated tool-call ids, tolerant argument parsing, ``extra`` splitting.

Sampling parameters a provider cannot accept are never sent silently: each adapter records them in
``ignored_params`` and the connection test reports them.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

import httpx
from rlgym_core import (
    Capabilities,
    ConnectionStatus,
    Message,
    ModelConfig,
    ModelResponse,
    SamplingParams,
    Usage,
)
from rlgym_core.tools import ToolSpec

from .base import FatalModelError, ModelError
from .http import HttpClient, redact

#: The trivial tool offered by connection tests and capability probes.
PROBE_TOOL = ToolSpec(
    name="report_status",
    description="Report the status of the connection test.",
    input_schema={
        "type": "object",
        "properties": {"status": {"type": "string", "enum": ["ok"], "description": 'Always "ok".'}},
        "required": ["status"],
        "additionalProperties": False,
    },
)
PROBE_SYSTEM = "This is an automated connection test. Follow the user's instruction exactly."
PROBE_USER = 'Call the report_status tool with status "ok".'
#: Room for a reasoning model to think briefly and still emit the probe tool call.
PROBE_MAX_TOKENS = 512
#: Enough to learn whether a request with tools is accepted at all.
CAPABILITY_PROBE_MAX_TOKENS = 16

_AUTH_STATUSES = frozenset({401, 403})
_RETRYABLE_STATUSES = frozenset({408, 409, 425, 429})
#: Provider error codes that mean "bad credentials" whatever the HTTP status (Gemini answers 400).
_CREDENTIAL_ERRORS = frozenset({"API_KEY_INVALID", "invalid_api_key", "authentication_error", "permission_error"})
_JSON_TYPE_NAMES = {dict: "object", list: "array", str: "string", bool: "boolean", int: "number", float: "number"}


def clean_endpoint(endpoint: str | None, *, default: str | None, provider: str, strip: Iterable[str] = ()) -> str:
    """Validated base URL without a trailing slash; ``strip`` lists path suffixes users tend to paste."""
    url = (endpoint or "").strip() or (default or "")
    if not url:
        raise FatalModelError(
            f"{provider} models need an endpoint URL (for example http://localhost:8000/v1)", provider=provider
        )
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise FatalModelError(f"{provider} endpoint must be an http(s) URL, got {redact(url)!r}", provider=provider)
    if parts.query or parts.fragment:
        raise FatalModelError(f"{provider} endpoint must not contain a query string or fragment", provider=provider)
    url = url.rstrip("/")
    for suffix in strip:
        if url.endswith(suffix):
            url = url[: -len(suffix)].rstrip("/")
    return url


def api_key_of(config: ModelConfig) -> str | None:
    """The configured API key without surrounding whitespace (a pasted newline is a common slip); None when blank."""
    return (config.api_key or "").strip() or None


def make_call_id(turn: int, index: int) -> str:
    """Deterministic id for a tool call of a provider (or protocol) that does not supply one."""
    return f"call_{turn}_{index}"


def assistant_turn(messages: Iterable[Message]) -> int:
    """1-based number of the assistant turn that the next response will be."""
    return sum(1 for message in messages if message.role == "assistant") + 1


def text_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def json_type_name(value: Any) -> str:
    return "null" if value is None else _JSON_TYPE_NAMES.get(type(value), type(value).__name__)


def clip(text: str, limit: int = 200) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def parse_arguments(raw: Any) -> tuple[dict[str, Any], str | None]:
    """Tool-call arguments as a dict, or ``({}, reason)`` when the provider sent something unusable.

    Accepts an object (Ollama, Anthropic, Gemini) or a JSON string (OpenAI format). Nothing is
    repaired or guessed: text that is not exactly one JSON object is reported, never raised.
    """
    if raw is None:
        return {}, None
    if isinstance(raw, dict):
        return raw, None
    if not isinstance(raw, str):
        return {}, f"tool arguments must be a JSON object, got {json_type_name(raw)}"
    if not raw.strip():
        return {}, None
    try:
        value = json.loads(raw)
    except ValueError as exc:
        return {}, f"tool arguments are not valid JSON ({exc}): {clip(raw)}"
    if value is None:
        return {}, None
    if isinstance(value, dict):
        return value, None
    return {}, f"tool arguments must be a JSON object, got {json_type_name(value)}: {clip(raw)}"


def usage_from(tokens_in: Any, tokens_out: Any) -> Usage:
    """``Usage`` from provider counters; ``reported=False`` when the provider sent neither."""
    known_in = isinstance(tokens_in, int) and not isinstance(tokens_in, bool)
    known_out = isinstance(tokens_out, int) and not isinstance(tokens_out, bool)
    if not known_in and not known_out:
        return Usage(tokens_in=0, tokens_out=0, reported=False)
    return Usage(tokens_in=tokens_in if known_in else 0, tokens_out=tokens_out if known_out else 0, reported=True)


def split_extra(extra: Mapping[str, Any], keys: Iterable[str]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Split ``extra`` into ``(the entries named in keys, everything else)`` without mutating it."""
    wanted = set(keys)
    picked = {key: value for key, value in extra.items() if key in wanted}
    rest = {key: value for key, value in extra.items() if key not in wanted}
    return picked, rest


def merge_stop(existing: Any, sequences: list[str], limit: int | None = None) -> list[str]:
    """Stop sequences configured by the user followed by ``sequences``, without duplicates."""
    merged = [existing] if isinstance(existing, str) else [item for item in existing or [] if isinstance(item, str)]
    for sequence in sequences:
        if sequence not in merged:
            merged.append(sequence)
    return merged if limit is None else merged[-limit:]


@dataclass(frozen=True)
class ToolProbe:
    """Outcome of :func:`probe_tools`."""

    response: ModelResponse
    #: A tool definition was part of the first request.
    offered: bool
    #: The provider answered that request successfully.
    accepted: bool
    #: Why the request with the tool failed (only when ``offered and not accepted``).
    rejection: ModelError | None = None

    @property
    def emitted(self) -> bool:
        return bool(self.response.message.tool_calls)


def may_be_tool_rejection(error: ModelError, *, lenient: bool = False) -> bool:
    """Could this failure be caused by the tool definition rather than by the configuration?

    Authentication, rate-limit and connection failures never are. ``lenient`` also treats HTTP 500/501
    as candidates: some self-hosted OpenAI-compatible servers answer unsupported tools that way.
    """
    status = error.status_code
    if status is None or status in _AUTH_STATUSES or status in _RETRYABLE_STATUSES:
        return False
    if _CREDENTIAL_ERRORS & {value for value in error.details.values() if isinstance(value, str)}:
        return False
    return status < 500 or (lenient and status in (500, 501))


async def probe_tools(adapter: HttpAdapter, *, max_tokens: int, offer: bool = True, lenient: bool = False) -> ToolProbe:
    """One minimal real request offering :data:`PROBE_TOOL` (plus one retry without it on rejection)."""
    config = adapter.config
    params = SamplingParams(
        temperature=config.temperature,
        max_output_tokens=max_tokens,
        timeout_seconds=config.timeout_seconds,
        extra=dict(config.extra_params),
    )
    messages = [Message(role="system", content=PROBE_SYSTEM), Message(role="user", content=PROBE_USER)]
    if not offer:
        return ToolProbe(await adapter.generate(messages, [], params), offered=False, accepted=False)
    try:
        return ToolProbe(await adapter.generate(messages, [PROBE_TOOL], params), offered=True, accepted=True)
    except ModelError as error:
        if not may_be_tool_rejection(error, lenient=lenient):
            raise
        try:
            response = await adapter.generate(messages, [], params)
        except ModelError:
            # The request fails with and without tools: the first error is the informative one.
            raise error from None
        return ToolProbe(response, offered=True, accepted=False, rejection=error)


def failure_hint(error: ModelError, config: ModelConfig) -> str:
    """One actionable sentence for a failed connection test."""
    status = error.status_code
    if status is None:
        return "Check that the endpoint URL is correct and that the server is running and reachable."
    if status == 401:
        return "The provider rejected the credentials; check the API key."
    if status == 403:
        return "Access was denied; check the API key's permissions and the account or region restrictions."
    if status == 404:
        return f"Check the model identifier {config.model_identifier!r} and the endpoint URL."
    if status == 429:
        return "The provider is rate limiting this key or its quota is exhausted."
    if status >= 500:
        return "The provider reported a server-side problem; try again later."
    return "The provider rejected the request; check the model identifier and the extra parameters."


class HttpAdapter:
    """Common behaviour of the provider adapters that speak HTTP."""

    #: Tool protocol spoken on the wire. Provider adapters are native; ``ReActAdapter`` reports "react".
    effective_tool_mode: str = "native"
    #: The most tool definitions one request may carry, where the provider states a limit.
    native_tool_limit: int | None = None
    #: Treat HTTP 500/501 as a possible "tools unsupported" answer while probing.
    _lenient_probe = False

    def __init__(
        self,
        config: ModelConfig,
        *,
        base_url: str,
        headers: Mapping[str, str] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.config = config
        self._http = HttpClient(
            provider=config.provider,
            base_url=base_url,
            headers=headers,
            secrets=[config.api_key, api_key_of(config)],
            transport=transport,
            timeout_seconds=config.timeout_seconds,
        )
        self._ignored_params: dict[str, str] = {}

    def __repr__(self) -> str:
        return f"{type(self).__name__}(model={self.config.model_identifier!r}, endpoint={self.endpoint!r})"

    @property
    def endpoint(self) -> str:
        """Base URL in use, with credentials masked."""
        return self._http.redact(self._http.base_url)

    @property
    def ignored_params(self) -> dict[str, str]:
        """Configured sampling parameters that were not sent, mapped to the reason."""
        return dict(self._ignored_params)

    def _ignore(self, name: str, reason: str) -> None:
        self._ignored_params.setdefault(name, reason)

    # ------------------------------------------------------------------ interface
    async def generate(self, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> ModelResponse:
        raise NotImplementedError

    def capabilities(self) -> Capabilities:
        raise NotImplementedError

    async def supports_native_tools(self) -> bool:
        """Does the configured model accept native tool definitions? May issue one request."""
        return True

    def stop_sequence_extra(self, sequences: list[str], extra: Mapping[str, Any]) -> dict[str, Any]:
        """``extra`` entries that make this provider stop at ``sequences`` (empty when unsupported)."""
        return {}

    async def aclose(self) -> None:
        await self._http.aclose()

    # ------------------------------------------------------------------ connection test
    async def test_connection(self) -> ConnectionStatus:
        try:
            return await self._test_connection()
        except ModelError as error:
            return self._failure_status(error)
        except Exception as error:  # noqa: BLE001 - a connection test must never raise
            message = self._http.redact(f"Connection test failed: {type(error).__name__}: {error}")
            return ConnectionStatus(ok=False, message=message, details=self._base_details())

    async def _test_connection(self) -> ConnectionStatus:
        probe = await probe_tools(self, max_tokens=PROBE_MAX_TOKENS, lenient=self._lenient_probe)
        return self._probe_status(probe, native=self._native_verdict(probe))

    def _native_verdict(self, probe: ToolProbe) -> bool | None:
        """Hosted APIs: accepting the tool definition is native tool calling."""
        return probe.accepted

    def _base_details(self) -> dict[str, Any]:
        return {
            "provider": self.config.provider,
            "model": self.config.model_identifier,
            "endpoint": self.endpoint,
            "tool_mode": self.config.tool_mode,
        }

    def _failure_status(self, error: ModelError, *, hint: str | None = None) -> ConnectionStatus:
        text = str(error).rstrip(".")
        message = self._http.redact(f"{text}. {hint or failure_hint(error, self.config)}")
        details = {**self._base_details(), "status_code": error.status_code, "transient": error.transient, **error.details}
        return ConnectionStatus(ok=False, message=message, details=details)

    def _probe_status(self, probe: ToolProbe, *, native: bool | None, details: Mapping[str, Any] | None = None) -> ConnectionStatus:
        response = probe.response
        finish = response.finish_reason
        lines = [f"Connected to {self.config.label} at {self.endpoint} in {response.latency_ms:.0f} ms."]
        if not probe.offered:
            lines.append("The model does not advertise tool calling, so no tool was offered; runs need the ReAct text protocol.")
        elif not probe.accepted:
            lines.append(
                "The request was rejected while a tool definition was attached and accepted without it, "
                "so native tool calling is unavailable; runs need the ReAct text protocol."
            )
        elif probe.emitted:
            lines.append("The model called the probe tool: native tool calling works.")
        else:
            lines.append(
                f"The tool definition was accepted, but the model did not call the probe tool (finish reason: {finish or 'not reported'})."
            )
        if self._ignored_params:
            ignored = "; ".join(f"{name} ({reason})" for name, reason in sorted(self._ignored_params.items()))
            lines.append(f"Not sent to the provider: {ignored}.")
        info: dict[str, Any] = {
            **self._base_details(),
            "tools_offered": probe.offered,
            "tools_accepted": probe.accepted,
            "tool_call_emitted": probe.emitted,
            "finish_reason": finish,
            "usage": response.usage.model_dump(),
            "ignored_params": self.ignored_params,
        }
        if probe.rejection is not None:
            info["tools_rejection"] = self._http.redact(str(probe.rejection))
        info.update(details or {})
        return ConnectionStatus(
            ok=True,
            latency_ms=response.latency_ms,
            message=self._http.redact(" ".join(lines)),
            resolved_model=response.resolved_model,
            native_tool_calling=native,
            details=info,
        )
