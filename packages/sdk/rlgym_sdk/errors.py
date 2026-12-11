"""Expected tool failures."""

from __future__ import annotations

from typing import Any

from rlgym_core import ErrorCode


class ToolError(Exception):
    """Raise from a tool for any *expected* failure.

    The engine converts it into ``{"ok": false, "error": {"code", "message", "details"}}`` and rolls
    back every database change made by the failing call.
    """

    def __init__(self, code: str | ErrorCode, message: str, details: dict[str, Any] | None = None) -> None:
        self.code = code.value if isinstance(code, ErrorCode) else str(code)
        self.message = message
        self.details = dict(details or {})
        super().__init__(f"{self.code}: {message}")


def validation_error(message: str, **details: Any) -> ToolError:
    return ToolError(ErrorCode.VALIDATION_ERROR, message, details)


def not_found(entity: str, identifier: Any, **details: Any) -> ToolError:
    return ToolError(ErrorCode.NOT_FOUND, f"{entity} {identifier!r} was not found.", {"entity": entity, "id": identifier, **details})


def permission_denied(message: str, **details: Any) -> ToolError:
    return ToolError(ErrorCode.PERMISSION_DENIED, message, details)


def invalid_transition(message: str, **details: Any) -> ToolError:
    return ToolError(ErrorCode.INVALID_TRANSITION, message, details)


def conflict(message: str, **details: Any) -> ToolError:
    return ToolError(ErrorCode.CONFLICT, message, details)


def limit_exceeded(message: str, **details: Any) -> ToolError:
    return ToolError(ErrorCode.LIMIT_EXCEEDED, message, details)
