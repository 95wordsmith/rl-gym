"""Gym-author SDK. Everything a gym package may import from the platform lives here.

    from rlgym_sdk import ToolContext, ToolError, ErrorCode
"""

from rlgym_core import ErrorCode, parse_iso, to_iso

from .context import FrozenClock, IdGenerator, Principal, ToolContext, page_meta, step_rng
from .database import (
    META_TABLE,
    SEQUENCE_TABLE,
    STEPS_TABLE,
    GymDatabase,
    ReadOnlyDatabaseError,
    ensure_internal_tables,
    placeholders,
    quote_ident,
)
from .errors import (
    ToolError,
    conflict,
    invalid_transition,
    limit_exceeded,
    not_found,
    permission_denied,
    validation_error,
)
from .verifier import verifier_result

__all__ = [
    "META_TABLE",
    "SEQUENCE_TABLE",
    "STEPS_TABLE",
    "ErrorCode",
    "FrozenClock",
    "GymDatabase",
    "IdGenerator",
    "Principal",
    "ReadOnlyDatabaseError",
    "ToolContext",
    "ToolError",
    "conflict",
    "ensure_internal_tables",
    "invalid_transition",
    "limit_exceeded",
    "not_found",
    "page_meta",
    "parse_iso",
    "permission_denied",
    "placeholders",
    "quote_ident",
    "step_rng",
    "to_iso",
    "validation_error",
    "verifier_result",
]
