"""Helpers shared by the tool-executor tests (imported by plain module name; see conftest.py)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from rlgym_core import ToolDefinition
from rlgym_toolexec import ToolExecutor, ToolRegistry

REPO_ROOT = Path(__file__).resolve().parents[3]
FAULTY_DIR = REPO_ROOT / "tests" / "fixtures" / "gyms" / "faulty"

EDITOR = "users:user_1"
VIEWER = "users:user_2"

WELL_BEHAVED = ["list_notes", "get_note", "create_note", "update_note", "delete_note"]
MISBEHAVING = [
    "crash",
    "bad_output",
    "huge_output",
    "partial_write_then_fail",
    "uses_rng_and_ids",
    "non_dict_return",
    "slow_query",
    "read_only_violation",
    "bad_error_code",
    "odd_return",
]
ALL_TOOLS = WELL_BEHAVED + MISBEHAVING
READ_ONLY_TOOLS = ["list_notes", "get_note", "bad_output", "huge_output", "non_dict_return", "slow_query", "read_only_violation", "bad_error_code"]
WRITE_TOOLS = [name for name in ALL_TOOLS if name not in READ_ONLY_TOOLS]


def tool_def(
    name: str,
    *,
    properties: Mapping[str, Any] | None = None,
    required: tuple[str, ...] = (),
    read_only: bool = False,
    permissions: tuple[str, ...] = (),
    output_schema: dict[str, Any] | None = None,
    paginated: bool = False,
    examples: tuple[dict[str, Any], ...] = (),
    input_schema: dict[str, Any] | None = None,
) -> ToolDefinition:
    """A tool definition for ad-hoc executors (tools that exist only inside one test)."""
    schema = input_schema or {
        "type": "object",
        "properties": dict(properties or {}),
        "required": list(required),
        "additionalProperties": False,
    }
    return ToolDefinition(
        name=name,
        description=f"Ad-hoc test tool {name}.",
        input_schema=schema,
        output_schema=output_schema,
        read_only=read_only,
        permissions=list(permissions),
        paginated=paginated,
        examples=[{"input": example} for example in examples],
    )


def adhoc_executor(
    tools: list[ToolDefinition],
    implementations: Mapping[str, Callable[..., Any]],
    *,
    definitions: dict[str, Any] | None = None,
    **options: Any,
) -> ToolExecutor:
    return ToolExecutor(ToolRegistry(tools, definitions), dict(implementations), **options)


class Recorder:
    """Wraps tool implementations and records which ones were actually invoked."""

    def __init__(self, implementations: Mapping[str, Callable[..., Any]]) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self._implementations = dict(implementations)

    def wrapped(self) -> dict[str, Callable[..., Any]]:
        def wrap(name: str, function: Callable[..., Any]) -> Callable[..., Any]:
            def call(ctx: Any, **arguments: Any) -> Any:
                self.calls.append((name, dict(arguments)))
                return function(ctx, **arguments)

            return call

        return {name: wrap(name, function) for name, function in self._implementations.items()}

    @property
    def names(self) -> list[str]:
        return [name for name, _ in self.calls]
