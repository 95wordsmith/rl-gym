"""Tool definitions and the tool runtime result contract (spec §4.2, §4.3)."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .common import SCHEMA_VERSION, Contract

TOOL_NAME_PATTERN = r"^[a-z][a-z0-9_]{0,63}$"

#: Name of the built-in terminal tool (enabled when ``stop_on_completion`` is false — D-16).
SUBMIT_FINAL_ANSWER_TOOL = "submit_final_answer"


class ErrorCode(str, Enum):
    """Standard tool error codes. Tools may only raise these."""

    VALIDATION_ERROR = "VALIDATION_ERROR"
    NOT_FOUND = "NOT_FOUND"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    INVALID_TRANSITION = "INVALID_TRANSITION"
    CONFLICT = "CONFLICT"
    LIMIT_EXCEEDED = "LIMIT_EXCEEDED"
    WRITE_DISABLED = "WRITE_DISABLED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


STANDARD_ERROR_CODES = frozenset(code.value for code in ErrorCode)


class ToolExample(Contract):
    input: dict[str, Any] = Field(default_factory=dict)
    output_summary: str | None = None


class ToolDefinition(Contract):
    name: str = Field(pattern=TOOL_NAME_PATTERN)
    description: str = Field(min_length=1)
    input_schema: dict[str, Any]
    output_schema: dict[str, Any] | None = None
    read_only: bool = False
    permissions: list[str] = Field(default_factory=list)
    idempotent: bool = False
    paginated: bool = False
    examples: list[ToolExample] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check(self) -> ToolDefinition:
        if self.input_schema.get("type") != "object":
            raise ValueError(f"tool {self.name!r}: input_schema.type must be 'object'")
        if self.name == SUBMIT_FINAL_ANSWER_TOOL:
            raise ValueError(f"{SUBMIT_FINAL_ANSWER_TOOL!r} is reserved for the platform")
        return self


class ToolsFile(Contract):
    """``tools/tools.json``: shared JSON-Schema ``definitions`` plus the tool list."""

    schema_version: str = SCHEMA_VERSION
    definitions: dict[str, Any] = Field(default_factory=dict)
    tools: list[ToolDefinition]

    @model_validator(mode="before")
    @classmethod
    def _accept_bare_list(cls, value: Any) -> Any:
        if isinstance(value, list):
            return {"tools": value}
        return value

    @model_validator(mode="after")
    def _unique(self) -> ToolsFile:
        seen: set[str] = set()
        for tool in self.tools:
            if tool.name in seen:
                raise ValueError(f"duplicate tool name {tool.name!r}")
            seen.add(tool.name)
        return self


class ToolErrorPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ToolMeta(BaseModel):
    model_config = ConfigDict(extra="allow")

    page: int | None = None
    page_size: int | None = None
    total: int | None = None
    has_more: bool | None = None
    truncated: bool = False
    note: str | None = None


class ToolResult(BaseModel):
    """Structured tool result returned to the model.

    Success: ``{"ok": true, "data": {...}, "meta": {...}}``;
    failure: ``{"ok": false, "error": {"code", "message", "details"}}``.
    """

    model_config = ConfigDict(extra="forbid")

    ok: bool
    data: Any | None = None
    meta: ToolMeta | None = None
    error: ToolErrorPayload | None = None

    @classmethod
    def failure(cls, code: str | ErrorCode, message: str, details: dict[str, Any] | None = None) -> ToolResult:
        value = code.value if isinstance(code, ErrorCode) else str(code)
        return cls(ok=False, error=ToolErrorPayload(code=value, message=message, details=details or {}))

    def to_wire(self) -> dict[str, Any]:
        """JSON form sent to the model (no null noise)."""
        if self.ok:
            wire: dict[str, Any] = {"ok": True, "data": self.data}
            if self.meta is not None:
                wire["meta"] = self.meta.model_dump(exclude_none=True)
            return wire
        assert self.error is not None
        return {"ok": False, "error": self.error.model_dump()}


class ToolSpec(BaseModel):
    """Provider-neutral tool description handed to model adapters."""

    model_config = ConfigDict(extra="forbid")

    name: str
    description: str
    input_schema: dict[str, Any]
