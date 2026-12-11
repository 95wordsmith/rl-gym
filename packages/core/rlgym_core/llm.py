"""Provider-neutral model contracts (spec §6)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Role = Literal["system", "user", "assistant", "tool"]
ProviderName = Literal["ollama", "openai", "anthropic", "gemini", "openai_compatible", "scripted"]
ToolMode = Literal["auto", "native", "react"]


class ToolCall(BaseModel):
    """Normalised tool call. ``parse_error`` is set when the provider returned unparsable arguments."""

    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    parse_error: str | None = None


class Message(BaseModel):
    model_config = ConfigDict(extra="ignore")

    role: Role
    content: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    #: For ``role == "tool"``.
    tool_call_id: str | None = None
    name: str | None = None
    #: Provider-supplied reasoning summary, verbatim. Never synthesised by the platform.
    reasoning_summary: str | None = None
    #: Opaque provider payload that must be echoed back verbatim (e.g. signed thinking blocks).
    provider_state: Any | None = None


class SamplingParams(BaseModel):
    model_config = ConfigDict(extra="ignore")

    temperature: float | None = None
    max_output_tokens: int | None = None
    seed: int | None = None
    timeout_seconds: float = 120.0
    extra: dict[str, Any] = Field(default_factory=dict)


class Usage(BaseModel):
    tokens_in: int = 0
    tokens_out: int = 0
    #: False when the provider did not report usage and the numbers are zero.
    reported: bool = True


class ModelResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: Message
    finish_reason: str | None = None
    usage: Usage = Field(default_factory=Usage)
    provider_response_id: str | None = None
    #: Concrete model version as reported by the provider, if any.
    resolved_model: str | None = None
    latency_ms: float = 0.0
    #: Number of ReAct parse errors folded into this response (text protocol only).
    protocol_error: str | None = None


class Capabilities(BaseModel):
    native_tool_calling: bool = False
    parallel_tool_calls: bool = False
    max_context: int | None = None
    reasoning_summaries: bool = False


class ConnectionStatus(BaseModel):
    ok: bool
    latency_ms: float | None = None
    message: str = ""
    resolved_model: str | None = None
    native_tool_calling: bool | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class ModelPricing(BaseModel):
    """Price per one million tokens, in USD."""

    input_per_million: float = 0.0
    output_per_million: float = 0.0

    def cost(self, tokens_in: int, tokens_out: int) -> float:
        return (tokens_in * self.input_per_million + tokens_out * self.output_per_million) / 1_000_000


class ModelConfig(BaseModel):
    """Runtime model configuration (credentials already decrypted; never serialised to clients)."""

    model_config = ConfigDict(extra="ignore")

    id: str | None = None
    display_name: str
    provider: ProviderName
    model_identifier: str
    endpoint: str | None = None
    api_key: str | None = Field(default=None, repr=False)
    context_window: int | None = None
    temperature: float | None = None
    max_output_tokens: int | None = None
    timeout_seconds: float = 120.0
    extra_params: dict[str, Any] = Field(default_factory=dict)
    pricing: ModelPricing = Field(default_factory=ModelPricing)
    tool_mode: ToolMode = "auto"

    @property
    def is_scripted(self) -> bool:
        return self.provider == "scripted"

    @property
    def label(self) -> str:
        return f"{self.provider}/{self.model_identifier}"
