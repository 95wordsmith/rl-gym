"""Shared HTTP plumbing for the provider adapters (decision D-14: raw ``httpx``, no vendor SDKs).

Every adapter talks to its provider through one :class:`HttpClient`, so all providers behave alike:

* **Timeouts** - each call takes its own limit (``SamplingParams.timeout_seconds``). It bounds the
  whole exchange, not only the gap between two socket reads.
* **Error mapping** - timeouts and connection failures raise ``TransientModelError``; an HTTP error
  status goes through ``classify_status`` (408/409/425/429/5xx are transient, every other 4xx is
  fatal). The message carries the provider's own error text, extracted from the response body.
* **Secrets** - configured secrets (API keys) and anything that looks like a credential are masked in
  every message and in ``ModelError.details``; ``repr()`` never shows headers. Exceptions are raised
  ``from None`` so that a chained ``httpx`` error cannot expose the request headers.
* **Latency** - wall-clock milliseconds per call, returned on :class:`HttpResult`.
* **Testability** - ``transport`` accepts an ``httpx.MockTransport``.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

import httpx

from .base import FatalModelError, ModelError, TransientModelError, classify_status

REDACTED = "***"
#: Shorter "secrets" are placeholders such as ``x`` or ``-``; masking them would only garble messages.
MIN_SECRET_LENGTH = 4
MAX_ERROR_CHARS = 500
CONNECT_TIMEOUT_SECONDS = 15.0
USER_AGENT = "rlgym-providers/0.1"

_CREDENTIAL_SCHEME = re.compile(r"\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{8,}", re.IGNORECASE)
_QUERY_SECRET = re.compile(r"([?&](?:api[-_]?key|key|token|access[-_]token)=)[^&#\s\"'<>]+", re.IGNORECASE)
_URL_USERINFO = re.compile(r"(https?://)[^/\s:@]+:[^/\s@]+@", re.IGNORECASE)
_HTML_TAG = re.compile(r"<[^>]+>")


def redact(text: str, secrets: Iterable[str | None] = ()) -> str:
    """Mask ``secrets`` and credential-looking fragments (bearer tokens, ``?key=``, URL passwords)."""
    for secret in sorted({s for s in secrets if s and len(s) >= MIN_SECRET_LENGTH}, key=len, reverse=True):
        text = text.replace(secret, REDACTED)
    text = _CREDENTIAL_SCHEME.sub(lambda match: f"{match.group(1)} {REDACTED}", text)
    text = _QUERY_SECRET.sub(lambda match: match.group(1) + REDACTED, text)
    return _URL_USERINFO.sub(lambda match: f"{match.group(1)}{REDACTED}@", text)


def _clip(text: str, limit: int = MAX_ERROR_CHARS) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def describe_error_body(payload: Any) -> tuple[str, dict[str, Any]]:
    """Human-readable message plus machine-readable codes from a provider error body.

    Understands OpenAI-style servers (``{"error": {"message", "type", "param", "code"}}``), Anthropic
    (``{"type": "error", "error": {"type", "message"}}``), Gemini
    (``{"error": {"code", "message", "status", "details"}}``), Ollama (``{"error": "..."}``) and
    FastAPI-based servers (``{"detail": ...}``). Unknown shapes yield ``("", {})``.
    """
    if isinstance(payload, list) and payload:
        payload = payload[0]
    if not isinstance(payload, dict):
        return "", {}
    message = ""
    details: dict[str, Any] = {}
    error = payload.get("error")
    if isinstance(error, str):
        message = error
    elif isinstance(error, dict):
        if isinstance(error.get("message"), str):
            message = error["message"]
        kind = error.get("type") or error.get("status")
        if isinstance(kind, str) and kind:
            details["error_type"] = kind
        if isinstance(error.get("code"), str) and error["code"]:
            details["error_code"] = error["code"]
        if isinstance(error.get("param"), str) and error["param"]:
            details["param"] = error["param"]
        nested = error.get("details")
        if isinstance(nested, dict) and isinstance(nested.get("error_code"), str):
            details["error_code"] = nested["error_code"]
        elif isinstance(nested, list):
            reasons = [item["reason"] for item in nested if isinstance(item, dict) and isinstance(item.get("reason"), str)]
            if reasons:
                details["error_reason"] = reasons[0]
    if not message:
        detail = payload.get("detail")
        if isinstance(detail, str):
            message = detail
        elif isinstance(detail, list):
            message = "; ".join(_validation_item(item) for item in detail if isinstance(item, dict) and item.get("msg"))
        elif isinstance(payload.get("message"), str):
            message = payload["message"]
    return message, details


def _validation_item(item: dict[str, Any]) -> str:
    """One entry of a FastAPI/pydantic validation error: ``body.seed: Extra inputs are not permitted``."""
    location = item.get("loc")
    where = ".".join(str(part) for part in location) if isinstance(location, list) else ""
    return f"{where}: {item['msg']}" if where else str(item["msg"])


@dataclass(frozen=True)
class HttpResult:
    """A successful (2xx) JSON response."""

    data: Any
    status_code: int
    latency_ms: float
    headers: Mapping[str, str] = field(default_factory=dict)


class HttpClient:
    """One provider endpoint: JSON in, JSON out, failures mapped to ``ModelError``."""

    def __init__(
        self,
        *,
        provider: str,
        base_url: str,
        headers: Mapping[str, str] | None = None,
        secrets: Iterable[str | None] = (),
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_seconds: float = 120.0,
    ) -> None:
        self.provider = provider
        self.base_url = base_url.rstrip("/")
        self._headers = dict(headers or {})
        self._secrets = tuple(secret for secret in secrets if secret)
        self._timeout_seconds = timeout_seconds
        self._client = httpx.AsyncClient(
            transport=transport,
            follow_redirects=False,
            headers={"Accept": "application/json", "User-Agent": USER_AGENT},
        )

    def __repr__(self) -> str:
        return f"HttpClient(provider={self.provider!r}, base_url={self.redact(self.base_url)!r})"

    def redact(self, text: str) -> str:
        return redact(text, self._secrets)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def get_json(self, path: str, *, timeout: float | None = None) -> HttpResult:
        return await self.request_json("GET", path, timeout=timeout)

    async def post_json(
        self, path: str, body: Any, *, timeout: float | None = None, headers: Mapping[str, str] | None = None
    ) -> HttpResult:
        return await self.request_json("POST", path, body=body, timeout=timeout, headers=headers)

    async def request_json(
        self,
        method: str,
        path: str,
        *,
        body: Any | None = None,
        timeout: float | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> HttpResult:
        limit = self._timeout_seconds if timeout is None else timeout
        url = f"{self.base_url}/{path.lstrip('/')}"
        where = f"{method} /{path.lstrip('/')}"
        send_headers = {**self._headers, **(headers or {})}
        content: bytes | None = None
        if body is not None:
            try:
                content = json.dumps(body, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
            except (TypeError, ValueError) as exc:
                raise self._failure(FatalModelError, f"{self.provider} request could not be encoded as JSON", exc) from None
            send_headers["Content-Type"] = "application/json"
        started = time.perf_counter()
        try:
            async with asyncio.timeout(limit):
                response = await self._client.request(
                    method,
                    url,
                    content=content,
                    headers=send_headers,
                    timeout=httpx.Timeout(limit, connect=min(limit, CONNECT_TIMEOUT_SECONDS)),
                )
        except (TimeoutError, httpx.TimeoutException):
            raise TransientModelError(
                f"{self.provider} request timed out after {limit:g}s ({where})", provider=self.provider
            ) from None
        except (httpx.InvalidURL, httpx.UnsupportedProtocol, httpx.LocalProtocolError) as exc:
            raise self._failure(FatalModelError, f"{self.provider} request could not be sent to {self.base_url}", exc) from None
        except httpx.HTTPError as exc:
            raise self._failure(TransientModelError, f"could not reach {self.provider} at {self.base_url}", exc) from None
        latency_ms = round((time.perf_counter() - started) * 1000, 3)

        status = response.status_code
        if status >= 400:
            raise self._status_error(response)
        if status >= 300:
            target = response.headers.get("location", "another address")
            raise FatalModelError(
                self.redact(f"{self.provider} answered {where} with a redirect (HTTP {status}) to {target}; check the endpoint URL"),
                status_code=status,
                provider=self.provider,
            )
        try:
            data = response.json()
        except ValueError:
            snippet = _clip(_HTML_TAG.sub(" ", response.text), 200) or "(empty body)"
            raise FatalModelError(
                self.redact(f"{self.provider} answered {where} with a non-JSON body (HTTP {status}): {snippet}; check the endpoint URL"),
                status_code=status,
                provider=self.provider,
            ) from None
        return HttpResult(data=data, status_code=status, latency_ms=latency_ms, headers=dict(response.headers))

    # ------------------------------------------------------------------ failures
    def _failure(self, kind: type[ModelError], summary: str, exc: Exception) -> ModelError:
        reason = _clip(str(exc)) or "no further detail"
        return kind(self.redact(f"{summary}: {type(exc).__name__}: {reason}"), provider=self.provider)

    def _status_error(self, response: httpx.Response) -> ModelError:
        status = response.status_code
        text = response.text
        try:
            payload = json.loads(text)
        except ValueError:
            payload = None
        message, details = describe_error_body(payload)
        if not message:
            message = _clip(_HTML_TAG.sub(" ", text)) or "(empty response body)"
        qualifier = details.get("error_code") or details.get("error_type")
        if qualifier and str(qualifier) not in message:
            message = f"{qualifier}: {message}"
        retry_after = response.headers.get("retry-after")
        if retry_after:
            details["retry_after"] = retry_after
        reason = f" {response.reason_phrase}" if response.reason_phrase else ""
        summary = f"{self.provider} request failed with HTTP {status}{reason}: {_clip(message)}"
        safe_details = {key: self.redact(value) if isinstance(value, str) else value for key, value in details.items()}
        return classify_status(status)(self.redact(summary), status_code=status, provider=self.provider, details=safe_details)
