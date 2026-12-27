"""Adapter construction from a ``ModelConfig``.

* :func:`create_adapter` builds the provider adapter itself (always native tool calling) and fails
  with a clear ``FatalModelError`` when the configuration lacks an endpoint or an API key. The
  scripted testing provider is not built here: ``ScriptedAdapter`` needs a task's oracle solution.
* :func:`resolve_adapter` also applies ``ModelConfig.tool_mode``:

  - ``"native"`` - the provider adapter, no probing;
  - ``"react"`` - the provider adapter wrapped in :class:`~rlgym_providers.react.ReActAdapter`;
  - ``"auto"`` - native when the model supports it, otherwise ReAct. Ollama models are checked with
    ``/api/show`` (no tokens used). An OpenAI-compatible endpoint is checked with one tiny request
    that carries a tool definition: endpoints that reject it get ReAct. OpenAI, Anthropic and Gemini
    are native without a probe.

* :func:`fit_to_tools` is called once a run knows how many tools it offers. A provider can limit the
  number of tool definitions in one request (OpenAI: 128). With more tools than that, a native adapter
  is wrapped in :class:`~rlgym_providers.catalogue.CatalogueAdapter`: the tools are listed in the
  instructions and the model calls them through one native function, so every tool stays available
  and the model keeps the provider's structured tool calling. A ReAct adapter needs no change.

Every adapter returned here exposes ``config``, ``effective_tool_mode`` (``"native"`` or ``"react"``),
``generate()``, ``capabilities()``, ``test_connection()`` and ``aclose()``.
"""

from __future__ import annotations

from typing import Any

import httpx
from rlgym_core import ModelConfig

from .anthropic import AnthropicAdapter
from .base import FatalModelError
from .catalogue import CALL_TOOL, CatalogueAdapter
from .common import HttpAdapter
from .gemini import GeminiAdapter
from .ollama import OllamaAdapter
from .openai_chat import OpenAIChatAdapter
from .react import ReActAdapter

ADAPTERS: dict[str, type[HttpAdapter]] = {
    "ollama": OllamaAdapter,
    "openai": OpenAIChatAdapter,
    "openai_compatible": OpenAIChatAdapter,
    "anthropic": AnthropicAdapter,
    "gemini": GeminiAdapter,
}


def create_adapter(config: ModelConfig, *, transport: httpx.AsyncBaseTransport | None = None) -> HttpAdapter:
    """The provider adapter for ``config``. ``transport`` replaces the network in tests."""
    if config.provider == "scripted":
        raise FatalModelError(
            "the scripted testing provider is not created by the factory; build a ScriptedAdapter from a task's oracle solution",
            provider=config.provider,
        )
    adapter_type = ADAPTERS.get(config.provider)
    if adapter_type is None:
        raise FatalModelError(f"unknown model provider {config.provider!r}", provider=config.provider)
    if not config.model_identifier.strip():
        raise FatalModelError(f"{config.provider} models need a model identifier", provider=config.provider)
    return adapter_type(config, transport=transport)


async def resolve_adapter(
    config: ModelConfig, *, transport: httpx.AsyncBaseTransport | None = None
) -> HttpAdapter | ReActAdapter:
    """The adapter a run should use: native tool calling, or the ReAct fallback (see module docstring)."""
    adapter = create_adapter(config, transport=transport)
    if config.tool_mode == "native":
        return adapter
    if config.tool_mode == "react":
        return ReActAdapter(adapter)
    try:
        native = await adapter.supports_native_tools()
    except BaseException:
        await adapter.aclose()
        raise
    return adapter if native else ReActAdapter(adapter)


def fit_to_tools(adapter: Any, tool_count: int) -> Any:
    """The adapter to use for a run that offers ``tool_count`` tools (see module docstring)."""
    limit = getattr(adapter, "native_tool_limit", None)
    if limit is None or tool_count <= limit or getattr(adapter, "effective_tool_mode", "native") != "native":
        return adapter
    return CatalogueAdapter(
        adapter,
        note=f"{tool_count} tools are offered and {adapter.config.provider} accepts at most {limit} tool definitions in one request, "
        f"so the tools are listed in the instructions and the model calls them through one native function, {CALL_TOOL}.",
    )
