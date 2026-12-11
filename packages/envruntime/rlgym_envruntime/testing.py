"""Data-driven tool tests for gym packages (D-20).

A gym ships ``tests/tool_cases.json``::

    {
      "state_machine_tools": ["update_ticket_status"],
      "cases": [
        {
          "id": "create_ticket_ok",
          "tool": "create_ticket",
          "principal": {"user_ref": "support_agents:agent_019"},      # optional acting-principal override
          "policy": {"allow_writes": false},                          # optional tool policy
          "setup": [{"tool": "...", "arguments": {...}}],            # optional steps that must succeed
          "arguments": {...},
          "expect": {
            "ok": true,
            "error_code": "NOT_FOUND",
            "data": {"ticket.status": "new"},                         # dotted path → literal / matcher
            "meta": {"total": {"gte": 1}},
            "error_details": {"current_status": "closed"},
            "error_message_contains": "closed",
            "state": [{"sql": "SELECT COUNT(*) AS n FROM tickets", "expect": {"values": {"n": 421}}}],
            "unchanged": true                                         # default: true for errors and read-only tools
          }
        }
      ]
    }

The same cases run in pytest for built-in gyms, in ``gymctl validate`` and inside the sandbox for
uploaded gyms. A failing call must leave the logical state hash untouched (no partial writes).
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from rlgym_core import ActingPrincipal, EpisodeConfig, Limits, SqlExpect, ToolPolicy, to_iso
from rlgym_core.matching import evaluate_sql_expect, match_fields

from .diff import state_hash
from .environment import Environment
from .package import GymPackage
from .sqlguard import SqlGuardError, assert_read_only_sql

_BIND = re.compile(r"(?<!:):([A-Za-z_][A-Za-z0-9_]*)")
_EXPECT_KEYS = {"ok", "error_code", "data", "meta", "error_details", "error_message_contains", "state", "unchanged"}
_CASE_KEYS = {"id", "tool", "description", "principal", "policy", "setup", "arguments", "expect", "seed"}


@dataclass
class CaseResult:
    case_id: str
    tool: str
    passed: bool
    problems: list[str] = field(default_factory=list)
    duration_ms: float = 0.0

    def __str__(self) -> str:
        status = "ok" if self.passed else "FAILED"
        return f"{self.case_id} [{self.tool}] {status}" + ("" if self.passed else ": " + "; ".join(self.problems))


def run_tool_case(env: Environment, case: dict[str, Any]) -> CaseResult:
    """Run one case on a fresh (not yet reset) environment instance."""
    started = time.perf_counter()
    case_id = str(case.get("id", "?"))
    tool = str(case.get("tool", "?"))
    problems: list[str] = []
    expect = case.get("expect") or {}

    unknown = (set(case) - _CASE_KEYS) | {f"expect.{key}" for key in set(expect) - _EXPECT_KEYS}
    if unknown:
        problems.append(f"unknown key(s) in case: {', '.join(sorted(unknown))}")
    if "ok" not in expect:
        problems.append("expect.ok is required")
    if problems:
        return CaseResult(case_id, tool, False, problems)

    try:
        config = EpisodeConfig(
            acting_principal_override=ActingPrincipal(**case["principal"]) if case.get("principal") else None,
            tool_policy=ToolPolicy(**(case.get("policy") or {})),
            limits=Limits(max_steps=1000, max_tool_calls=1000),
            validate_outputs=True,
            step_diff=False,
        )
        env.reset(seed=int(case.get("seed", 0)), episode_config=config)
        for index, step in enumerate(case.get("setup") or []):
            result = env.step({"tool_name": step["tool"], "arguments": step.get("arguments") or {}})
            wire = result.observation.data or {}
            if not wire.get("ok") and not step.get("allow_error"):
                problems.append(f"setup[{index}] {step['tool']} failed: {wire.get('error')}")
        if problems:
            return CaseResult(case_id, tool, False, problems, _elapsed(started))

        before = state_hash(env.db)
        result = env.step({"tool_name": tool, "arguments": case.get("arguments") or {}})
        wire = result.observation.data or {}
        after = state_hash(env.db)

        if bool(wire.get("ok")) != bool(expect["ok"]):
            problems.append(f"expected ok={expect['ok']}, got {_brief(wire)}")
        error = wire.get("error") or {}
        if "error_code" in expect and error.get("code") != expect["error_code"]:
            problems.append(f"expected error code {expect['error_code']}, got {_brief(wire)}")
        if expect.get("error_message_contains") and str(expect["error_message_contains"]).lower() not in str(error.get("message", "")).lower():
            problems.append(f"error message {error.get('message')!r} does not contain {expect['error_message_contains']!r}")
        problems += [f"data.{p}" for p in match_fields(wire.get("data"), expect.get("data"))]
        problems += [f"meta.{p}" for p in match_fields(wire.get("meta") or {}, expect.get("meta"))]
        problems += [f"error.details.{p}" for p in match_fields(error.get("details") or {}, expect.get("error_details"))]
        if result.info.gym_bugs:
            problems += [f"gym bug: {bug}" for bug in result.info.gym_bugs]

        definition = env.package.registry.get(tool)
        default_unchanged = (not expect["ok"]) or bool(definition and definition.read_only)
        if expect.get("unchanged", default_unchanged) and before != after:
            summary = env.diff_summary().model_dump()
            problems.append(f"state changed although it must not (diff vs. initial state: {summary})")
        if expect.get("unchanged") is False and before == after:
            problems.append("state did not change although expect.unchanged is false")

        status = env.status
        params = {"principal_id": env.principal.user_id, "episode_start": to_iso(status.initial_time), "seed": status.seed}
        for index, check in enumerate(expect.get("state") or []):
            sql = check["sql"]
            try:
                assert_read_only_sql(sql, env.db.dialect)
                names = set(_BIND.findall(sql))
                rows = env.db.query(sql, {name: params[name] for name in names})
                passed, actual, explanation = evaluate_sql_expect(rows, SqlExpect(**check["expect"]))
            except (SqlGuardError, KeyError, ValueError, Exception) as exc:  # noqa: BLE001 - reported as a case failure
                problems.append(f"state[{index}] could not be evaluated: {type(exc).__name__}: {exc}")
                continue
            if not passed:
                problems.append(f"state[{index}] {explanation} (actual: {actual})")
    except Exception as exc:  # noqa: BLE001 - a crashing case is a failing case
        problems.append(f"case crashed: {type(exc).__name__}: {exc}")
    return CaseResult(case_id, tool, not problems, problems, _elapsed(started))


def _elapsed(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 3)


def _brief(wire: dict[str, Any]) -> str:
    if wire.get("ok"):
        return "ok=True"
    error = wire.get("error") or {}
    return f"ok=False {error.get('code')}: {error.get('message')}"


def run_tool_cases(
    package: GymPackage,
    env_factory: Callable[[], Environment],
    *,
    cleanup: Callable[[Environment], None] | None = None,
    only: set[str] | None = None,
) -> list[CaseResult]:
    """Run every case of ``package`` (each on its own fresh instance)."""
    results: list[CaseResult] = []
    for case in package.tool_cases():
        if only is not None and case.get("id") not in only:
            continue
        env = env_factory()
        try:
            results.append(run_tool_case(env, case))
        finally:
            try:
                env.close()
            finally:
                if cleanup is not None:
                    cleanup(env)
    return results


def coverage_problems(package: GymPackage) -> list[str]:
    """Check that the cases cover what the spec requires of every tool (§8).

    Every tool needs a success case and an invalid-input case; tools guarded by a permission that
    some role lacks need a permission-denied case; tools declared in ``state_machine_tools`` need an
    invalid-transition case.
    """
    spec = package.tool_case_spec()
    cases = spec["cases"]
    registry = package.registry
    problems: list[str] = []
    if not cases:
        return ["tests/tool_cases.json is missing or contains no cases"]

    seen: set[str] = set()
    by_tool: dict[str, list[dict[str, Any]]] = {}
    for case in cases:
        case_id = case.get("id")
        if not case_id:
            problems.append("a case has no id")
            continue
        if case_id in seen:
            problems.append(f"duplicate case id {case_id!r}")
        seen.add(case_id)
        if registry.get(case.get("tool", "")) is None:
            problems.append(f"case {case_id!r} targets unknown tool {case.get('tool')!r}")
            continue
        by_tool.setdefault(case["tool"], []).append(case)

    def has(tool: str, *, ok: bool | None = None, code: str | None = None) -> bool:
        for case in by_tool.get(tool, []):
            expect = case.get("expect") or {}
            if ok is not None and expect.get("ok") is ok and code is None:
                return True
            if code is not None and expect.get("error_code") == code:
                return True
        return False

    roles = package.manifest.environment.roles
    state_machine_tools = list(spec.get("state_machine_tools") or [])
    for name in state_machine_tools:
        if registry.get(name) is None:
            problems.append(f"state_machine_tools lists unknown tool {name!r}")
    for name in registry.names():
        definition = registry.get(name)
        assert definition is not None
        if not has(name, ok=True):
            problems.append(f"tool {name!r} has no success case")
        if not has(name, code="VALIDATION_ERROR"):
            problems.append(f"tool {name!r} has no invalid-input (VALIDATION_ERROR) case")
        deniable = any(
            "*" not in granted and any(permission not in granted for permission in definition.permissions)
            for granted in roles.values()
        )
        if definition.permissions and deniable and not has(name, code="PERMISSION_DENIED"):
            problems.append(f"tool {name!r} requires {definition.permissions} but has no PERMISSION_DENIED case")
        if name in state_machine_tools and not has(name, code="INVALID_TRANSITION"):
            problems.append(f"tool {name!r} is a state-machine tool but has no INVALID_TRANSITION case")
    return problems
