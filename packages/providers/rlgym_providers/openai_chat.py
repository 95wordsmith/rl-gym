"""OpenAI Chat Completions adapter - ``provider="openai"`` and ``provider="openai_compatible"``.

Wire format (https://developers.openai.com/api/reference/resources/chat), non-streaming:

* ``POST {endpoint}/chat/completions`` with ``Authorization: Bearer <key>``. OpenAI's endpoint is
  ``https://api.openai.com/v1``. An OpenAI-compatible server (vLLM, LM Studio, OpenRouter, Ollama's
  ``/v1``) needs an explicit endpoint and works without a key. An endpoint without a path gets ``/v1``.
* Tools: ``{"type": "function", "function": {"name", "description", "parameters"}}``.
* Assistant tool calls: ``tool_calls[].function.arguments`` is a JSON *string*. Arguments that do not
  parse become ``ToolCall.parse_error`` and never raise. The raw strings are kept in
  ``Message.provider_state`` so the next request echoes them byte for byte.
* Tool results: ``{"role": "tool", "tool_call_id", "content"}``.
* ``usage.prompt_tokens`` / ``usage.completion_tokens`` (``Usage.reported`` is false when absent),
  ``id`` -> ``provider_response_id``, ``model`` -> ``resolved_model``, ``finish_reason`` verbatim.
* Reasoning text is taken verbatim from ``message.reasoning`` or ``message.reasoning_content`` when a
  compatible server returns it (OpenAI's own Chat Completions API returns none). OpenRouter's
  ``reasoning_details`` are echoed back unmodified, as its documentation requires.

Sampling: ``temperature``, ``seed`` and the token limit are sent when set, then ``SamplingParams.extra``
is merged into the body (``model``, ``messages``, ``stream`` and ``n`` cannot be overridden). The token
limit is ``max_completion_tokens`` for OpenAI and ``max_tokens`` for compatible servers. When a
provider answers HTTP 400/422 saying that one of ``max_tokens`` / ``max_completion_tokens`` /
``temperature`` / ``seed`` / ``stop`` is unsupported, the request is repeated with the limit renamed or
the parameter left out; the adapter remembers this and lists it in ``ignored_params``.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

import httpx
from rlgym_core import Capabilities, Message, ModelConfig, ModelResponse, SamplingParams, ToolCall
from rlgym_core.tools import ToolSpec

from .base import FatalModelError, TransientModelError, classify_status
from .common import (
    CAPABILITY_PROBE_MAX_TOKENS,
    HttpAdapter,
    ToolProbe,
    api_key_of,
    assistant_turn,
    clean_endpoint,
    make_call_id,
    merge_stop,
    parse_arguments,
    probe_tools,
    text_or_none,
    usage_from,
)
from .http import HttpResult, describe_error_body

DEFAULT_ENDPOINT = "https://api.openai.com/v1"
STATE_KEY = "openai"
MAX_STOP_SEQUENCES = 4

_MAX_TOKEN_FIELDS = ("max_completion_tokens", "max_tokens")
_DROPPABLE = ("temperature", "seed", "stop")
_FIXED_FIELDS = frozenset({"model", "messages", "stream", "stream_options", "n"})
_UNSUPPORTED_CODES = frozenset({"unsupported_parameter", "unsupported_value", "unknown_parameter"})
_UNSUPPORTED_MARKERS = (
    "unsupported",
    "not supported",
    "does not support",
    "unrecognized",
    "unknown",
    "unexpected",
    "not permitted",
    "not allowed",
    "extra inputs",
    "extra fields",
)
_MAX_ADJUSTMENTS = 4


def _with_api_version(url: str) -> str:
    """``http://host:8000`` -> ``http://host:8000/v1`` (compatible servers serve the API under /v1)."""
    return f"{url}/v1" if urlsplit(url).path in ("", "/") else url


def _content_text(content: Any) -> str | None:
    """Message content as text. Some servers return a list of typed parts instead of a string."""
    if isinstance(content, list):
        texts = [part["text"] for part in content if isinstance(part, dict) and isinstance(part.get("text"), str)]
        return "".join(texts) or None
    return text_or_none(content)


#: OpenAI accepts at most this many tool definitions in one request.
OPENAI_TOOL_LIMIT = 128


class OpenAIChatAdapter(HttpAdapter):
    """Chat Completions over raw HTTP for OpenAI and OpenAI-compatible servers."""

    _lenient_probe = True

    def __init__(self, config: ModelConfig, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._compatible = config.provider == "openai_compatible"
        key = api_key_of(config)
        if not self._compatible and not key:
            raise FatalModelError("openai models need an API key", provider=config.provider)
        endpoint = clean_endpoint(
            config.endpoint,
            default=None if self._compatible else DEFAULT_ENDPOINT,
            provider=config.provider,
            strip=("/chat/completions",),
        )
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        super().__init__(config, base_url=_with_api_version(endpoint), headers=headers, transport=transport)
        self._max_tokens_field: str | None = "max_tokens" if self._compatible else "max_completion_tokens"
        self._limit_renamed = False
        self._dropped: set[str] = set()
        self._tools_accepted: bool | None = None
        self._saw_reasoning = False
        # OpenAI refuses a request with more ("array_above_max_length"). Other servers that speak the
        # same protocol have limits of their own, which are not known here.
        self.native_tool_limit = None if self._compatible else OPENAI_TOOL_LIMIT

    # ------------------------------------------------------------------ capabilities
    def capabilities(self) -> Capabilities:
        return Capabilities(
            native_tool_calling=self._tools_accepted is not False,
            parallel_tool_calls=True,
            max_context=self.config.context_window,
            reasoning_summaries=self._saw_reasoning,
        )

    async def supports_native_tools(self) -> bool:
        """OpenAI: yes. Compatible servers: one tiny request tells whether tool definitions are accepted."""
        if not self._compatible:
            return True
        if self._tools_accepted is None:
            probe = await probe_tools(self, max_tokens=CAPABILITY_PROBE_MAX_TOKENS, lenient=True)
            self._tools_accepted = probe.accepted
        return self._tools_accepted

    def _native_verdict(self, probe: ToolProbe) -> bool | None:
        self._tools_accepted = probe.accepted
        if not self._compatible:
            return probe.accepted
        # A compatible server may accept ``tools`` and ignore them: only an emitted call proves support.
        if not probe.accepted:
            return False
        return True if probe.emitted else None

    def stop_sequence_extra(self, sequences: list[str], extra: Mapping[str, Any]) -> dict[str, Any]:
        return {"stop": merge_stop(extra.get("stop"), sequences, MAX_STOP_SEQUENCES)}

    # ------------------------------------------------------------------ request
    def _message(self, message: Message) -> dict[str, Any]:
        if message.role == "tool":
            return {"role": "tool", "tool_call_id": message.tool_call_id or "", "content": message.content or ""}
        if message.role != "assistant":
            return {"role": message.role, "content": message.content or ""}
        payload: dict[str, Any] = {"role": "assistant", "content": message.content or ""}
        state = message.provider_state.get(STATE_KEY) if isinstance(message.provider_state, dict) else None
        state = state if isinstance(state, dict) else {}
        raw_arguments = state.get("tool_arguments") if isinstance(state.get("tool_arguments"), dict) else {}
        if message.tool_calls:
            payload["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.name,
                        "arguments": raw_arguments[call.id]
                        if isinstance(raw_arguments.get(call.id), str)
                        else json.dumps(call.arguments, ensure_ascii=False),
                    },
                }
                for call in message.tool_calls
            ]
        if state.get("reasoning_details"):
            payload["reasoning_details"] = state["reasoning_details"]
        return payload

    def build_body(self, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": self.config.model_identifier,
            "messages": [self._message(message) for message in messages],
        }
        if tools:
            body["tools"] = [
                {"type": "function", "function": {"name": tool.name, "description": tool.description, "parameters": tool.input_schema}}
                for tool in tools
            ]
        if params.temperature is not None:
            body["temperature"] = params.temperature
        if params.max_output_tokens is not None and self._max_tokens_field:
            body[self._max_tokens_field] = params.max_output_tokens
        if params.seed is not None:
            body["seed"] = params.seed
        for key, value in params.extra.items():
            if key in _FIXED_FIELDS:
                continue
            if key in _MAX_TOKEN_FIELDS:
                # An explicit limit in the extra parameters replaces the one derived from the settings.
                for field in _MAX_TOKEN_FIELDS:
                    body.pop(field, None)
                if self._limit_renamed and self._max_tokens_field:
                    key = self._max_tokens_field
                elif self._max_tokens_field is None:
                    continue
            body[key] = value
        for name in self._dropped:
            body.pop(name, None)
        return body

    def _adjust(self, body: dict[str, Any], error: FatalModelError) -> bool:
        """Rename the token limit or drop a sampling parameter that the provider called unsupported."""
        if error.status_code not in (400, 422):
            return False
        text = str(error).lower()
        code = str(error.details.get("error_code") or "")
        param = error.details.get("param")

        def rejected(name: str) -> bool:
            if name not in body:
                return False
            named = param == name or re.search(rf"(?<![a-z0-9_]){re.escape(name)}(?![a-z0-9_])", text) is not None
            return named and (code in _UNSUPPORTED_CODES or any(marker in text for marker in _UNSUPPORTED_MARKERS))

        for field in _MAX_TOKEN_FIELDS:
            if not rejected(field):
                continue
            value = body.pop(field)
            if self._limit_renamed:
                self._max_tokens_field = None
                self._ignore("max_output_tokens", "the provider accepts neither max_tokens nor max_completion_tokens")
            else:
                other = _MAX_TOKEN_FIELDS[1 - _MAX_TOKEN_FIELDS.index(field)]
                body[other] = value
                self._max_tokens_field = other
                self._limit_renamed = True
            return True
        for name in _DROPPABLE:
            if rejected(name):
                del body[name]
                self._dropped.add(name)
                self._ignore(name, "rejected by the provider as unsupported for this model")
                return True
        return False

    # ------------------------------------------------------------------ generate
    async def generate(self, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> ModelResponse:
        turn = assistant_turn(messages)
        body = self.build_body(messages, tools, params)
        for _ in range(_MAX_ADJUSTMENTS):
            try:
                result = await self._http.post_json("chat/completions", body, timeout=params.timeout_seconds)
            except FatalModelError as error:
                if not self._adjust(body, error):
                    raise
                continue
            return self._parse(result, turn)
        result = await self._http.post_json("chat/completions", body, timeout=params.timeout_seconds)
        return self._parse(result, turn)

    def _parse(self, result: HttpResult, turn: int) -> ModelResponse:
        data = result.data if isinstance(result.data, dict) else {}
        provider = self.config.provider
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            text, details = describe_error_body(data)
            if text:
                # Some gateways report an upstream failure inside an HTTP 200 body.
                code = data["error"].get("code") if isinstance(data.get("error"), dict) else None
                status = code if isinstance(code, int) and 400 <= code <= 599 else None
                kind = classify_status(status) if status else FatalModelError
                raise kind(
                    self._http.redact(f"{provider} returned an error inside a successful response: {text}"),
                    status_code=status,
                    provider=provider,
                    details=details,
                )
            raise TransientModelError(f"{provider} returned a response without choices", provider=provider)
        choice = choices[0]
        raw = choice.get("message") if isinstance(choice.get("message"), dict) else {}

        calls: list[ToolCall] = []
        raw_arguments: dict[str, str] = {}
        for index, item in enumerate(raw.get("tool_calls") or []):
            function = item.get("function") if isinstance(item, dict) and isinstance(item.get("function"), dict) else {}
            call_id = text_or_none(item.get("id") if isinstance(item, dict) else None) or make_call_id(turn, index)
            arguments, problem = parse_arguments(function.get("arguments"))
            name = function.get("name") if isinstance(function.get("name"), str) else ""
            if not name:
                problem = problem or "the provider returned a tool call without a function name"
            if isinstance(function.get("arguments"), str):
                raw_arguments[call_id] = function["arguments"]
            calls.append(ToolCall(id=call_id, name=name, arguments=arguments, parse_error=problem))

        content = _content_text(raw.get("content"))
        if content is None and not calls:
            content = text_or_none(raw.get("refusal"))
        reasoning = text_or_none(raw.get("reasoning")) or text_or_none(raw.get("reasoning_content"))
        self._saw_reasoning = self._saw_reasoning or reasoning is not None

        state: dict[str, Any] = {}
        if raw_arguments:
            state["tool_arguments"] = raw_arguments
        if isinstance(raw.get("reasoning_details"), list) and raw["reasoning_details"]:
            state["reasoning_details"] = raw["reasoning_details"]
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        return ModelResponse(
            message=Message(
                role="assistant",
                content=content,
                tool_calls=calls,
                reasoning_summary=reasoning,
                provider_state={STATE_KEY: state} if state else None,
            ),
            finish_reason=text_or_none(choice.get("finish_reason")),
            usage=usage_from(usage.get("prompt_tokens"), usage.get("completion_tokens")),
            provider_response_id=text_or_none(data.get("id")),
            resolved_model=text_or_none(data.get("model")),
            latency_ms=result.latency_ms,
        )
