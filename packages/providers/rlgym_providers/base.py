"""Adapter interface shared by every model provider (spec §6)."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from rlgym_core import Capabilities, ConnectionStatus, Message, ModelConfig, ModelResponse, SamplingParams
from rlgym_core.tools import ToolSpec


class ModelError(Exception):
    """A model call failed.

    ``details`` carries secret-free, machine-readable facts about the failure when the provider
    supplied them (``error_type``, ``error_code``, ``param``, ``retry_after``).
    """

    transient = False

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        provider: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.status_code = status_code
        self.provider = provider
        self.details: dict[str, Any] = dict(details or {})
        super().__init__(message)


class TransientModelError(ModelError):
    """Worth retrying: 429, 5xx, timeouts, dropped connections."""

    transient = True


class FatalModelError(ModelError):
    """Retrying will not help: bad credentials, bad request, unknown model."""


@runtime_checkable
class ModelAdapter(Protocol):
    config: ModelConfig

    async def generate(self, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> ModelResponse: ...

    async def test_connection(self) -> ConnectionStatus: ...

    def capabilities(self) -> Capabilities: ...

    async def aclose(self) -> None: ...


def classify_status(status_code: int) -> type[ModelError]:
    if status_code in (408, 409, 425, 429) or status_code >= 500:
        return TransientModelError
    return FatalModelError
