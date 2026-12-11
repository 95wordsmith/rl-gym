"""Anthropic adapter - the Messages API (``provider="anthropic"``).

Wire format (Claude API reference, raw HTTP):

* ``POST {endpoint}/v1/messages`` with the headers ``x-api-key`` and ``anthropic-version``. The default
  endpoint is ``https://api.anthropic.com`` and the default version is ``2026-10-21``.
* The system prompt is the top-level ``system`` field, never a message.
* Tools: ``{"name", "description", "input_schema"}``.
* Assistant tool calls are ``tool_use`` content blocks (``id``, ``name``, ``input`` as an object).
* Tool results are ``tool_result`` blocks (``tool_use_id``, ``content``) in a ``user`` message.
  Consecutive tool messages are merged into one user message, in order, with the result blocks ahead
  of any text. Adjacent turns of the same role are merged so that roles alternate.
* ``max_tokens`` is required: ``SamplingParams.max_output_tokens`` or :data:`DEFAULT_MAX_TOKENS`.
* ``stop_reason`` -> ``finish_reason`` verbatim; ``usage.input_tokens`` (plus the cache read/creation
  counters, which are reported separately) and ``usage.output_tokens``; ``id`` and ``model``.

Thinking. The raw ``content`` list of every response is kept in ``Message.provider_state`` and sent
back exactly as received: ``thinking`` / ``redacted_thinking`` blocks carry signatures that are bound
to the conversation, and current models think even when ``extra_params`` do not ask for it.
``Message.reasoning_summary`` is the text of the ``thinking`` blocks, verbatim (it is empty unless
the request asks for it, e.g. ``extra_params={"thinking": {"type": "adaptive", "display":
"summarized"}}``). A message without ``provider_state`` is rebuilt from its text and tool calls.

Sampling. API version ``2026-10-21`` rejects ``temperature``, ``top_p`` and ``top_k`` on every model,
so they are not sent there; the Messages API has no ``seed``. Both facts are recorded in
``ignored_params``. To send a temperature to a model that still accepts one, set
``extra_params={"anthropic_version": "2023-06-01"}``. ``extra_params["anthropic_beta"]`` (a string or a
list) becomes the ``anthropic-beta`` header; every other entry is merged into the request body.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import httpx
from rlgym_core import Capabilities, Message, ModelConfig, ModelResponse, SamplingParams, ToolCall
from rlgym_core.tools import ToolSpec

from .base import FatalModelError, TransientModelError
from .common import (
    HttpAdapter,
    api_key_of,
    assistant_turn,
    clean_endpoint,
    make_call_id,
    merge_stop,
    parse_arguments,
    text_or_none,
    usage_from,
)
from .http import HttpResult, describe_error_body

DEFAULT_ENDPOINT = "https://api.anthropic.com"
DEFAULT_API_VERSION = "2026-10-21"
#: First API version that rejects ``temperature`` / ``top_p`` / ``top_k`` on every model.
SAMPLING_REMOVED_IN = "2026-10-21"
#: Non-streaming default when the model configuration sets no output limit.
DEFAULT_MAX_TOKENS = 16000
STATE_KEY = "anthropic"

_ADAPTER_KEYS = frozenset({"anthropic_version", "anthropic_beta"})
_FIXED_FIELDS = frozenset({"model", "messages", "system", "tools", "stream"})
_SAMPLING_FIELDS = frozenset({"temperature", "top_p", "top_k"})
_SAMPLING_REASON = (
    f"not accepted by API version {SAMPLING_REMOVED_IN} and later; "
    'set extra_params {"anthropic_version": "2023-06-01"} for a model that still accepts it'
)


def _api_version(extra: Mapping[str, Any]) -> str:
    return str(extra.get("anthropic_version") or DEFAULT_API_VERSION)


def _returns_thinking_text(thinking: Any) -> bool:
    if not isinstance(thinking, dict) or thinking.get("type") in (None, "disabled"):
        return False
    display = thinking.get("display")
    return display == "summarized" or (display is None and thinking.get("type") == "enabled")


class AnthropicAdapter(HttpAdapter):
    """Claude over the raw Messages API."""

    def __init__(self, config: ModelConfig, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        key = api_key_of(config)
        if not key:
            raise FatalModelError("anthropic models need an API key", provider=config.provider)
        endpoint = clean_endpoint(
            config.endpoint, default=DEFAULT_ENDPOINT, provider=config.provider, strip=("/v1/messages", "/v1")
        )
        super().__init__(config, base_url=endpoint, headers={"x-api-key": key}, transport=transport)

    def capabilities(self) -> Capabilities:
        return Capabilities(
            native_tool_calling=True,
            parallel_tool_calls=True,
            max_context=self.config.context_window,
            reasoning_summaries=_returns_thinking_text(self.config.extra_params.get("thinking")),
        )

    def stop_sequence_extra(self, sequences: list[str], extra: Mapping[str, Any]) -> dict[str, Any]:
        return {"stop_sequences": merge_stop(extra.get("stop_sequences"), sequences)}

    # ------------------------------------------------------------------ request
    @staticmethod
    def _assistant_blocks(message: Message) -> list[dict[str, Any]]:
        state = message.provider_state.get(STATE_KEY) if isinstance(message.provider_state, dict) else None
        if isinstance(state, dict) and isinstance(state.get("content"), list) and state["content"]:
            return state["content"]
        blocks: list[dict[str, Any]] = []
        if message.content and message.content.strip():
            blocks.append({"type": "text", "text": message.content})
        for call in message.tool_calls:
            blocks.append({"type": "tool_use", "id": call.id, "name": call.name, "input": call.arguments})
        return blocks

    def convert_messages(self, messages: list[Message]) -> tuple[str, list[dict[str, Any]]]:
        """``(system prompt, alternating user/assistant turns)`` for a provider-neutral history."""
        system: list[str] = []
        turns: list[dict[str, Any]] = []

        def add(role: str, blocks: list[dict[str, Any]]) -> None:
            if not blocks:
                return
            if turns and turns[-1]["role"] == role:
                turns[-1]["content"].extend(blocks)
            else:
                turns.append({"role": role, "content": list(blocks)})

        for message in messages:
            if message.role == "system":
                if message.content:
                    system.append(message.content)
            elif message.role == "user":
                # The API rejects text blocks without non-whitespace text.
                if message.content and message.content.strip():
                    add("user", [{"type": "text", "text": message.content}])
            elif message.role == "tool":
                result: dict[str, Any] = {"type": "tool_result", "tool_use_id": message.tool_call_id or ""}
                if message.content:
                    result["content"] = message.content
                add("user", [result])
            else:
                add("assistant", self._assistant_blocks(message))
        for turn in turns:
            if turn["role"] != "user":
                continue
            results = [block for block in turn["content"] if block.get("type") == "tool_result"]
            if results and len(results) != len(turn["content"]):
                turn["content"] = results + [block for block in turn["content"] if block.get("type") != "tool_result"]
        return "\n\n".join(system), turns

    def build_body(self, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> dict[str, Any]:
        sampling_allowed = _api_version(params.extra) < SAMPLING_REMOVED_IN
        system, turns = self.convert_messages(messages)
        body: dict[str, Any] = {
            "model": self.config.model_identifier,
            "max_tokens": params.max_output_tokens or DEFAULT_MAX_TOKENS,
        }
        if system:
            body["system"] = system
        body["messages"] = turns
        if tools:
            body["tools"] = [
                {"name": tool.name, "description": tool.description, "input_schema": tool.input_schema} for tool in tools
            ]
        if params.temperature is not None:
            if sampling_allowed:
                body["temperature"] = params.temperature
            else:
                self._ignore("temperature", _SAMPLING_REASON)
        if params.seed is not None:
            self._ignore("seed", "the Messages API has no seed parameter")
        for key, value in params.extra.items():
            if key in _ADAPTER_KEYS or key in _FIXED_FIELDS:
                continue
            if key in _SAMPLING_FIELDS and not sampling_allowed:
                self._ignore(key, _SAMPLING_REASON)
                continue
            body[key] = value
        thinking = body.get("thinking")
        budget = thinking.get("budget_tokens") if isinstance(thinking, dict) else None
        if isinstance(budget, int) and isinstance(body["max_tokens"], int) and body["max_tokens"] <= budget:
            # ``max_tokens`` must exceed a manual thinking budget: keep the visible-output allowance on top.
            body["max_tokens"] += budget
        return body

    def _headers(self, extra: Mapping[str, Any]) -> dict[str, str]:
        headers = {"anthropic-version": _api_version(extra)}
        beta = extra.get("anthropic_beta")
        if isinstance(beta, str) and beta:
            headers["anthropic-beta"] = beta
        elif isinstance(beta, list) and beta:
            headers["anthropic-beta"] = ",".join(str(item) for item in beta)
        return headers

    # ------------------------------------------------------------------ generate
    async def generate(self, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> ModelResponse:
        turn = assistant_turn(messages)
        body = self.build_body(messages, tools, params)
        result = await self._http.post_json(
            "v1/messages", body, timeout=params.timeout_seconds, headers=self._headers(params.extra)
        )
        return self._parse(result, turn)

    def _parse(self, result: HttpResult, turn: int) -> ModelResponse:
        data = result.data if isinstance(result.data, dict) else {}
        blocks = data.get("content")
        if not isinstance(blocks, list):
            text, details = describe_error_body(data)
            if text:
                raise FatalModelError(
                    self._http.redact(f"anthropic returned an error inside a successful response: {text}"),
                    provider="anthropic",
                    details=details,
                )
            raise TransientModelError("anthropic returned a response without content", provider="anthropic")
        texts: list[str] = []
        thoughts: list[str] = []
        calls: list[ToolCall] = []
        for block in blocks:
            if not isinstance(block, dict):
                continue
            kind = block.get("type")
            if kind == "text" and isinstance(block.get("text"), str):
                texts.append(block["text"])
            elif kind == "thinking" and isinstance(block.get("thinking"), str) and block["thinking"]:
                thoughts.append(block["thinking"])
            elif kind == "tool_use":
                arguments, problem = parse_arguments(block.get("input"))
                name = block.get("name") if isinstance(block.get("name"), str) else ""
                if not name:
                    problem = problem or "the provider returned a tool call without a name"
                call_id = text_or_none(block.get("id")) or make_call_id(turn, len(calls))
                calls.append(ToolCall(id=call_id, name=name, arguments=arguments, parse_error=problem))
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        counters = [usage.get(key) for key in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")]
        known = [value for value in counters if isinstance(value, int) and not isinstance(value, bool)]
        return ModelResponse(
            message=Message(
                role="assistant",
                content="".join(texts) or None,
                tool_calls=calls,
                reasoning_summary="\n\n".join(thoughts) or None,
                provider_state={STATE_KEY: {"content": blocks}} if blocks else None,
            ),
            finish_reason=text_or_none(data.get("stop_reason")),
            usage=usage_from(sum(known) if known else None, usage.get("output_tokens")),
            provider_response_id=text_or_none(data.get("id")),
            resolved_model=text_or_none(data.get("model")),
            latency_ms=result.latency_ms,
        )
