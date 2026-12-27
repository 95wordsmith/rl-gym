"""Model providers behind one adapter interface (spec §6)."""

from .anthropic import AnthropicAdapter
from .base import FatalModelError, ModelAdapter, ModelError, TransientModelError, classify_status
from .catalogue import CatalogueAdapter
from .common import HttpAdapter
from .factory import create_adapter, fit_to_tools, resolve_adapter
from .gemini import GeminiAdapter
from .gemini_schema import to_gemini_schema
from .http import HttpClient, HttpResult, redact
from .ollama import OllamaAdapter, OllamaModelInfo
from .openai_chat import OpenAIChatAdapter
from .react import ParsedReply, ReActAdapter, parse_reply, rewrite_history
from .scripted import DEFAULT_FINAL_ANSWER, ScriptedAdapter, resolve_references, scripted_model_config

__all__ = [
    "DEFAULT_FINAL_ANSWER",
    "AnthropicAdapter",
    "FatalModelError",
    "GeminiAdapter",
    "HttpAdapter",
    "HttpClient",
    "HttpResult",
    "ModelAdapter",
    "ModelError",
    "OllamaAdapter",
    "OllamaModelInfo",
    "OpenAIChatAdapter",
    "ParsedReply",
    "CatalogueAdapter",
    "ReActAdapter",
    "ScriptedAdapter",
    "TransientModelError",
    "classify_status",
    "create_adapter",
    "parse_reply",
    "redact",
    "fit_to_tools",
    "resolve_adapter",
    "resolve_references",
    "rewrite_history",
    "scripted_model_config",
    "to_gemini_schema",
]
