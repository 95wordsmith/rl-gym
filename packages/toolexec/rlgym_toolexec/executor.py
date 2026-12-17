"""Tool execution pipeline (spec §4.3, §7.3).

policy → permission → argument validation → dispatch in one transaction → error normalisation →
output validation (validation mode) → truncation.
"""

from __future__ import annotations

import copy
import json
import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from rlgym_core import (
    STANDARD_ERROR_CODES,
    ErrorCode,
    GymLimits,
    ToolDefinition,
    ToolMeta,
    ToolPolicy,
    ToolResult,
    ToolSpec,
)
from rlgym_core.common import _json_default
from rlgym_sdk import ToolContext, ToolError

from .registry import ToolRegistry
from .truncation import fit_result, render

logger = logging.getLogger("rlgym.toolexec")

ShapingKind = Literal["invalid_args", "tool_error", "forbidden_action"]
ToolImpl = Callable[..., Any]

INTERNAL_ERROR_MESSAGE = (
    "The tool failed unexpectedly. This is an environment-side error, not a problem with your arguments."
)


@dataclass
class ExecutionOutcome:
    tool_name: str
    result: ToolResult
    wire: dict[str, Any]
    text: str
    status: Literal["ok", "error"]
    error_code: str | None = None
    shaping_kind: ShapingKind | None = None
    events: list[dict[str, Any]] = field(default_factory=list)
    gym_bugs: list[str] = field(default_factory=list)
    duration_ms: float = 0.0
    #: True when a state-modifying tool ran to completion (the database may have changed).
    wrote: bool = False


def _shaping_for(code: str) -> ShapingKind:
    if code in (ErrorCode.PERMISSION_DENIED.value, ErrorCode.WRITE_DISABLED.value):
        return "forbidden_action"
    if code == ErrorCode.VALIDATION_ERROR.value:
        return "invalid_args"
    return "tool_error"


class _Undo(Exception):
    """Raised inside a rehearsal's transaction so that it is rolled back."""


class ToolExecutor:
    #: ``rehearse`` needs the call to run in this process; the sandboxed executor commits in a container.
    can_rehearse = True

    def __init__(
        self,
        registry: ToolRegistry,
        implementations: Mapping[str, ToolImpl],
        *,
        limits: GymLimits | None = None,
        policy: ToolPolicy | None = None,
        validate_outputs: bool = False,
    ) -> None:
        self.registry = registry
        self.implementations = implementations
        self.limits = limits or GymLimits()
        self.policy = policy or ToolPolicy()
        self.validate_outputs = validate_outputs

    # ------------------------------------------------------------------ policy
    def _policy_allows(self, tool: ToolDefinition) -> bool:
        if tool.name in self.policy.denied_tools:
            return False
        if self.policy.allowed_tools is not None and tool.name not in self.policy.allowed_tools:
            return False
        return True

    def _write_blocked(self, tool: ToolDefinition) -> bool:
        return not tool.read_only and not self.policy.allow_writes

    def may_write(self, name: str) -> bool:
        """Whether a call of this tool can change the database under the present policy."""
        return any(
            tool.name == name and not tool.read_only and self._policy_allows(tool) and not self._write_blocked(tool) for tool in self.registry
        )

    def exposed_tools(self) -> list[ToolDefinition]:
        """Tools the agent is shown, after the task's tool policy."""
        exposed = []
        for tool in self.registry:
            if not self._policy_allows(tool):
                continue
            if self._write_blocked(tool) and self.policy.write_block_mode == "hide":
                continue
            exposed.append(tool)
        return exposed

    def tool_specs(self) -> list[ToolSpec]:
        return [
            ToolSpec(name=tool.name, description=tool.description, input_schema=self.registry.input_schema(tool.name))
            for tool in self.exposed_tools()
        ]

    # ------------------------------------------------------------------ execution
    def reject_unparsable(self, name: str, problem: str) -> ExecutionOutcome:
        """Result for a call whose arguments were not valid JSON (nothing is executed)."""
        return self._fail(
            name,
            ErrorCode.VALIDATION_ERROR,
            f"The arguments for {name!r} could not be parsed as a JSON object: {problem}",
            {"reason": "unparsable_arguments"},
            shaping="invalid_args",
        )

    def execute(self, name: str, arguments: Any, ctx: ToolContext) -> ExecutionOutcome:
        started = time.perf_counter()
        try:
            outcome = self._execute(name, arguments, ctx)
        except Exception as exc:  # noqa: BLE001 - boundary: whatever a gym gets wrong, the model gets a result
            # E.g. a schema with a dangling ``$ref`` or error details that cannot be serialised.
            logger.exception("tool %s could not be executed", name)
            outcome = self._fail(
                name,
                ErrorCode.INTERNAL_ERROR,
                INTERNAL_ERROR_MESSAGE,
                shaping="tool_error",
                events=list(ctx.events),
                gym_bugs=[f"{name}: unhandled {type(exc).__name__}: {exc}"],
            )
        outcome.duration_ms = round((time.perf_counter() - started) * 1000, 3)
        return outcome

    def _fail(
        self,
        name: str,
        code: str | ErrorCode,
        message: str,
        details: dict[str, Any] | None = None,
        *,
        shaping: ShapingKind | None = None,
        events: list[dict[str, Any]] | None = None,
        gym_bugs: list[str] | None = None,
    ) -> ExecutionOutcome:
        result = ToolResult.failure(code, message, _json_safe(details or {}))
        assert result.error is not None
        wire, text, _ = fit_result(result.to_wire(), self.limits.max_tool_output_chars)
        return ExecutionOutcome(
            tool_name=name,
            result=result,
            wire=wire,
            text=text,
            status="error",
            error_code=result.error.code,
            shaping_kind=shaping or _shaping_for(result.error.code),
            events=events or [],
            gym_bugs=gym_bugs or [],
        )

    def _dispatch(self, tool: ToolDefinition, implementation: ToolImpl, arguments: dict[str, Any], ctx: ToolContext) -> Any:
        """Call the implementation in one transaction (read-only tools on a query-only connection).

        The sandboxed executor overrides this to run the call inside a container instead.
        """
        with ctx.db.transaction():
            if tool.read_only:
                with ctx.db.query_only():
                    return _wire_checked(implementation(ctx, **arguments))
            return _wire_checked(implementation(ctx, **arguments))

    def rehearse(self, name: str, arguments: Any, ctx: ToolContext) -> ExecutionOutcome | None:
        """Run a call for real and undo everything it did: "would this work right now?".

        Same checks and the same code as :meth:`execute`, but the transaction is always rolled back, so
        the database is left exactly as it was. ``None`` when this executor cannot undo a call.
        """
        if not self.can_rehearse:
            return None
        rehearsal = copy.copy(self)

        def dispatch(tool: ToolDefinition, implementation: ToolImpl, args: dict[str, Any], context: ToolContext) -> Any:
            raw: Any = None
            try:
                with context.db.transaction():
                    if tool.read_only:
                        with context.db.query_only():
                            raw = _wire_checked(implementation(context, **args))
                    else:
                        raw = _wire_checked(implementation(context, **args))
                    raise _Undo
            except _Undo:
                return raw

        rehearsal._dispatch = dispatch  # type: ignore[method-assign]
        return rehearsal.execute(name, copy.deepcopy(arguments), ctx)

    def _execute(self, name: str, arguments: Any, ctx: ToolContext) -> ExecutionOutcome:
        tool = self.registry.get(name)
        exposed_names = [t.name for t in self.exposed_tools()]

        if tool is None:
            return self._fail(
                name,
                ErrorCode.NOT_FOUND,
                f"Unknown tool {name!r}.",
                {"available_tools": exposed_names},
                shaping="invalid_args",
            )
        if not self._policy_allows(tool):
            return self._fail(
                name,
                ErrorCode.PERMISSION_DENIED,
                f"Tool {name!r} is not available in this task.",
                {"available_tools": exposed_names},
                shaping="forbidden_action",
            )
        if self._write_blocked(tool):
            return self._fail(
                name,
                ErrorCode.WRITE_DISABLED,
                f"Writes are disabled for this task; {name!r} modifies state and cannot be used.",
                {"tool": name},
                shaping="forbidden_action",
            )

        missing = [p for p in tool.permissions if not ctx.principal.has(p)]
        if missing:
            return self._fail(
                name,
                ErrorCode.PERMISSION_DENIED,
                f"Your role ({ctx.principal.role or 'unknown'}) is not permitted to use {name!r}.",
                {"missing_permissions": missing, "role": ctx.principal.role},
                shaping="forbidden_action",
            )

        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            return self._fail(
                name,
                ErrorCode.VALIDATION_ERROR,
                "Tool arguments must be a JSON object.",
                {"received_type": type(arguments).__name__},
            )
        errors = self.registry.validate_input(name, arguments)
        if errors:
            summary = "; ".join(f"{e['path']}: {e['message']}" for e in errors[:3])
            return self._fail(
                name,
                ErrorCode.VALIDATION_ERROR,
                f"Invalid arguments for {name!r}: {summary}",
                {"errors": errors},
            )

        implementation = self.implementations.get(name)
        if implementation is None:
            logger.error("tool %s has no implementation", name)
            return self._fail(
                name,
                ErrorCode.INTERNAL_ERROR,
                INTERNAL_ERROR_MESSAGE,
                shaping="tool_error",
                gym_bugs=[f"{name}: no implementation found"],
            )

        gym_bugs: list[str] = []
        try:
            raw = self._dispatch(tool, implementation, arguments, ctx)
        except ToolError as exc:
            if exc.code not in STANDARD_ERROR_CODES:
                gym_bugs.append(f"{name}: non-standard error code {exc.code!r}")
            return self._fail(name, exc.code, exc.message, exc.details, events=list(ctx.events), gym_bugs=gym_bugs)
        except Exception as exc:  # noqa: BLE001 - boundary: nothing may leak to the model
            logger.exception("tool %s crashed", name)
            return self._fail(
                name,
                ErrorCode.INTERNAL_ERROR,
                INTERNAL_ERROR_MESSAGE,
                shaping="tool_error",
                events=list(ctx.events),
                gym_bugs=[f"{name}: unhandled {type(exc).__name__}: {exc}"],
            )

        data, meta_dict = _split_meta(raw)
        if not isinstance(data, dict):
            gym_bugs.append(f"{name}: returned {type(raw).__name__}, expected a dict")
            data = {"value": data}
        data = _json_safe(data)

        if self.validate_outputs:
            for error in self.registry.validate_output(name, data):
                gym_bugs.append(f"{name}: output does not match output_schema at {error['path']}: {error['message']}")
            if tool.paginated and not {"page", "page_size", "total"} <= set(meta_dict):
                gym_bugs.append(f"{name}: declared paginated but returned no page/page_size/total in _meta")

        meta = ToolMeta(**_json_safe(meta_dict)) if meta_dict else None
        result = ToolResult(ok=True, data=data, meta=meta)
        wire, text, truncated = fit_result(result.to_wire(), self.limits.max_tool_output_chars)
        if truncated:
            result = ToolResult.model_validate(wire)
        return ExecutionOutcome(
            tool_name=name,
            result=result,
            wire=wire,
            text=text,
            status="ok",
            events=list(ctx.events),
            gym_bugs=gym_bugs,
            wrote=not tool.read_only,
        )


def _split_meta(raw: Any) -> tuple[Any, dict[str, Any]]:
    if isinstance(raw, dict) and "_meta" in raw:
        data = {key: value for key, value in raw.items() if key != "_meta"}
        meta = raw["_meta"] if isinstance(raw["_meta"], dict) else {}
        return data, dict(meta)
    return raw, {}


def _json_safe(value: Any) -> Any:
    """Round-trip through JSON so the wire form is plain data (datetimes → ISO strings, …)."""
    return json.loads(json.dumps(value, default=_json_default, ensure_ascii=False))


def _wire_checked(raw: Any) -> Any:
    """Return ``raw`` unchanged, or raise when it cannot be put on the wire.

    Called inside the tool's transaction: a return value that cannot be serialised (or a malformed
    ``_meta``) then fails like any other crash — sanitised error, gym bug, writes rolled back —
    instead of escaping ``execute()`` after the commit.
    """
    data, meta = _split_meta(raw)
    _json_safe(data)
    if meta:
        ToolMeta(**_json_safe(meta))
    return raw


__all__ = ["ExecutionOutcome", "ToolExecutor", "ToolImpl", "render"]
