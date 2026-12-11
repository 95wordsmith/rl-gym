"""Ollama adapter - the native ``/api/chat`` endpoint (``provider="ollama"``).

Wire format (https://docs.ollama.com/api/chat, checked against a live Ollama 0.40.11 server):

* ``POST {endpoint}/api/chat`` with ``stream: false``; the default endpoint is ``http://localhost:11434``.
  An API key is optional (sent as ``Authorization: Bearer`` for hosted Ollama).
* Tools: ``{"type": "function", "function": {"name", "description", "parameters"}}``.
* Tool calls arrive in ``message.tool_calls[].function`` with ``arguments`` as an *object*, and with an
  ``id`` on current servers (a ``call_<turn>_<index>`` id is generated when it is missing).
* Tool results go back as ``{"role": "tool", "content", "tool_name", "tool_call_id"}``.
* Sampling lives in ``options``: ``temperature``, ``num_predict`` (max output tokens), ``seed`` and
  ``num_ctx`` (from ``ModelConfig.context_window``). ``SamplingParams.extra`` entries named ``think``,
  ``format``, ``keep_alive``, ``logprobs`` and ``top_logprobs`` are top-level request fields; an
  ``options`` dict and every other entry (``top_p``, ``stop``, ...) are merged into ``options``.
* Usage: ``prompt_eval_count`` / ``eval_count``. ``done_reason`` -> ``finish_reason`` ("stop" even for
  tool calls). There is no response id.
* ``message.thinking`` -> ``Message.reasoning_summary``, verbatim, and is sent back with the assistant
  message as the Ollama documentation's tool loop does.

Capabilities come from ``POST /api/show`` (``capabilities`` contains ``"tools"`` for tool-capable
models) and are cached on the adapter. ``list_models()`` reads ``GET /api/tags``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import httpx
from rlgym_core import (
    Capabilities,
    ConnectionStatus,
    Message,
    ModelConfig,
    ModelResponse,
    SamplingParams,
    ToolCall,
)
from rlgym_core.tools import ToolSpec

from .base import FatalModelError, ModelError, TransientModelError
from .common import (
    CAPABILITY_PROBE_MAX_TOKENS,
    PROBE_MAX_TOKENS,
    HttpAdapter,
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
from .http import HttpResult

DEFAULT_ENDPOINT = "http://localhost:11434"
#: Metadata requests (``/api/show``, ``/api/tags``) answer quickly or not at all.
METADATA_TIMEOUT_SECONDS = 30.0

_TOP_LEVEL_EXTRAS = frozenset({"think", "format", "keep_alive", "logprobs", "top_logprobs"})
_FIXED_FIELDS = frozenset({"model", "messages", "stream", "tools"})


@dataclass(frozen=True)
class OllamaModelInfo:
    """What ``/api/show`` says about the configured model."""

    #: ``None`` on servers that do not report capabilities.
    capabilities: tuple[str, ...] | None
    context_length: int | None = None
    family: str | None = None
    parameter_size: str | None = None
    quantization_level: str | None = None

    @property
    def supports_tools(self) -> bool | None:
        return None if self.capabilities is None else "tools" in self.capabilities

    @property
    def supports_thinking(self) -> bool:
        return self.capabilities is not None and "thinking" in self.capabilities


class OllamaAdapter(HttpAdapter):
    """Native Ollama chat over raw HTTP."""

    def __init__(self, config: ModelConfig, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        endpoint = clean_endpoint(
            config.endpoint, default=DEFAULT_ENDPOINT, provider=config.provider, strip=("/api/chat", "/api", "/v1")
        )
        key = api_key_of(config)
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        super().__init__(config, base_url=endpoint, headers=headers, transport=transport)
        self._info: OllamaModelInfo | None = None
        self._tools: bool | None = None

    def _metadata_timeout(self) -> float:
        return min(self.config.timeout_seconds, METADATA_TIMEOUT_SECONDS)

    # ------------------------------------------------------------------ discovery
    async def list_models(self) -> list[dict[str, Any]]:
        """Models installed on the server (``GET /api/tags``) as JSON-serialisable dicts, sorted by name."""
        result = await self._http.get_json("api/tags", timeout=self._metadata_timeout())
        entries = result.data.get("models") if isinstance(result.data, dict) else None
        models: list[dict[str, Any]] = []
        for entry in entries or []:
            name = (text_or_none(entry.get("name")) or text_or_none(entry.get("model"))) if isinstance(entry, dict) else None
            if not name:
                continue
            details = entry.get("details") if isinstance(entry.get("details"), dict) else {}
            model: dict[str, Any] = {
                "name": name,
                "size": entry.get("size"),
                "parameter_size": details.get("parameter_size"),
                "family": details.get("family"),
                "quantization_level": details.get("quantization_level"),
                "modified_at": entry.get("modified_at"),
                "digest": entry.get("digest"),
            }
            if isinstance(entry.get("capabilities"), list):
                model["capabilities"] = list(entry["capabilities"])
            if isinstance(details.get("context_length"), int):
                model["context_length"] = details["context_length"]
            models.append(model)
        return sorted(models, key=lambda item: item["name"])

    async def model_info(self, *, refresh: bool = False) -> OllamaModelInfo:
        """Capabilities and context length of the configured model (``POST /api/show``), cached."""
        if self._info is None or refresh:
            result = await self._http.post_json(
                "api/show", {"model": self.config.model_identifier}, timeout=self._metadata_timeout()
            )
            data = result.data if isinstance(result.data, dict) else {}
            details = data.get("details") if isinstance(data.get("details"), dict) else {}
            info = data.get("model_info") if isinstance(data.get("model_info"), dict) else {}
            context = info.get(f"{info.get('general.architecture')}.context_length")
            capabilities = data.get("capabilities")
            self._info = OllamaModelInfo(
                capabilities=tuple(str(item) for item in capabilities) if isinstance(capabilities, list) else None,
                context_length=context if isinstance(context, int) else None,
                family=text_or_none(details.get("family")),
                parameter_size=text_or_none(details.get("parameter_size")),
                quantization_level=text_or_none(details.get("quantization_level")),
            )
        return self._info

    async def supports_native_tools(self) -> bool:
        if self._tools is None:
            info = await self.model_info()
            if info.supports_tools is None:
                # Servers that predate the capability list: ask with a tiny request instead.
                self._tools = (await probe_tools(self, max_tokens=CAPABILITY_PROBE_MAX_TOKENS)).accepted
            else:
                self._tools = info.supports_tools
        return self._tools

    def capabilities(self) -> Capabilities:
        """Uses the cached ``/api/show`` answer; before any probe, tool calling is assumed."""
        info = self._info
        native = self._tools
        if native is None:
            native = info.supports_tools if info is not None and info.supports_tools is not None else True
        return Capabilities(
            native_tool_calling=native,
            parallel_tool_calls=native,
            max_context=self.config.context_window or (info.context_length if info else None),
            reasoning_summaries=bool(info and info.supports_thinking),
        )

    def stop_sequence_extra(self, sequences: list[str], extra: Mapping[str, Any]) -> dict[str, Any]:
        options = extra.get("options") if isinstance(extra.get("options"), dict) else {}
        return {"stop": merge_stop(extra.get("stop") or options.get("stop"), sequences)}

    # ------------------------------------------------------------------ request
    def build_body(self, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> dict[str, Any]:
        names: dict[str, str] = {}
        wire: list[dict[str, Any]] = []
        for message in messages:
            if message.role == "assistant":
                item: dict[str, Any] = {"role": "assistant", "content": message.content or ""}
                if message.reasoning_summary:
                    item["thinking"] = message.reasoning_summary
                if message.tool_calls:
                    item["tool_calls"] = [
                        {"id": call.id, "type": "function", "function": {"index": index, "name": call.name, "arguments": call.arguments}}
                        for index, call in enumerate(message.tool_calls)
                    ]
                    names.update({call.id: call.name for call in message.tool_calls})
            elif message.role == "tool":
                call_id = message.tool_call_id or ""
                item = {
                    "role": "tool",
                    "content": message.content or "",
                    "tool_name": message.name or names.get(call_id, ""),
                    "tool_call_id": call_id,
                }
            else:
                item = {"role": message.role, "content": message.content or ""}
            wire.append(item)

        body: dict[str, Any] = {"model": self.config.model_identifier, "messages": wire, "stream": False}
        if tools:
            body["tools"] = [
                {"type": "function", "function": {"name": tool.name, "description": tool.description, "parameters": tool.input_schema}}
                for tool in tools
            ]
        options: dict[str, Any] = {}
        if params.temperature is not None:
            options["temperature"] = params.temperature
        if params.max_output_tokens is not None:
            options["num_predict"] = params.max_output_tokens
        if params.seed is not None:
            options["seed"] = params.seed
        if self.config.context_window:
            options["num_ctx"] = self.config.context_window
        for key, value in params.extra.items():
            if key in _FIXED_FIELDS:
                continue
            if key == "options":
                if isinstance(value, dict):
                    options.update(value)
            elif key in _TOP_LEVEL_EXTRAS:
                body[key] = value
            else:
                options[key] = value
        if options:
            body["options"] = options
        return body

    # ------------------------------------------------------------------ generate
    async def generate(self, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> ModelResponse:
        turn = assistant_turn(messages)
        body = self.build_body(messages, tools, params)
        result = await self._http.post_json("api/chat", body, timeout=params.timeout_seconds)
        return self._parse(result, turn)

    def _parse(self, result: HttpResult, turn: int) -> ModelResponse:
        data = result.data if isinstance(result.data, dict) else {}
        raw = data.get("message")
        if not isinstance(raw, dict):
            if isinstance(data.get("error"), str):
                raise FatalModelError(self._http.redact(f"ollama returned an error: {data['error']}"), provider="ollama")
            raise TransientModelError("ollama returned a response without a message", provider="ollama")
        calls: list[ToolCall] = []
        for index, item in enumerate(raw.get("tool_calls") or []):
            function = item.get("function") if isinstance(item, dict) and isinstance(item.get("function"), dict) else {}
            arguments, problem = parse_arguments(function.get("arguments"))
            name = function.get("name") if isinstance(function.get("name"), str) else ""
            if not name:
                problem = problem or "the provider returned a tool call without a function name"
            call_id = (text_or_none(item.get("id")) if isinstance(item, dict) else None) or make_call_id(turn, index)
            calls.append(ToolCall(id=call_id, name=name, arguments=arguments, parse_error=problem))
        return ModelResponse(
            message=Message(
                role="assistant",
                content=text_or_none(raw.get("content")),
                tool_calls=calls,
                reasoning_summary=text_or_none(raw.get("thinking")),
            ),
            finish_reason=text_or_none(data.get("done_reason")),
            usage=usage_from(data.get("prompt_eval_count"), data.get("eval_count")),
            provider_response_id=None,
            resolved_model=text_or_none(data.get("model")),
            latency_ms=result.latency_ms,
        )

    # ------------------------------------------------------------------ connection test
    def _failure_status(self, error: ModelError, *, hint: str | None = None) -> ConnectionStatus:
        if hint is None and error.status_code is None:
            hint = "Check that Ollama is running (`ollama serve`) and that the endpoint URL is correct."
        return super()._failure_status(error, hint=hint)

    async def _test_connection(self) -> ConnectionStatus:
        model = self.config.model_identifier
        try:
            info = await self.model_info(refresh=True)
        except FatalModelError as error:
            if error.status_code != 404:
                raise
            hint = f"Model {model!r} is not installed on this Ollama server; pull it with `ollama pull {model}`."
            return self._failure_status(error, hint=hint)
        probe = await probe_tools(self, max_tokens=PROBE_MAX_TOKENS, offer=info.supports_tools is not False)
        native = probe.offered and probe.accepted
        self._tools = native
        details = {
            "capabilities": list(info.capabilities) if info.capabilities is not None else None,
            "context_length": info.context_length,
            "family": info.family,
            "parameter_size": info.parameter_size,
            "quantization_level": info.quantization_level,
        }
        return self._probe_status(probe, native=native, details=details)
