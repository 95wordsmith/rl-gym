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

**Look-ups** make a case independent of one particular database. Anywhere inside ``arguments``,
``setup[].arguments``, ``expect.data``, ``expect.meta`` and ``expect.error_details`` a value may be::

    {"$sql": "SELECT id FROM tickets WHERE status = 'open' ORDER BY id LIMIT 1"}   # first column of the first row
    {"$sql": "...", "as": "string"}        # converted: string | integer | number | boolean | json
    {"$sql": "... LIMIT 200", "matches": "^HRC\\d{7}$"}   # first row whose value has the shape the tool accepts
    {"$principal": "id"}                   # the acting user's id (or any field of their record)

A look-up query may use ``:principal_id`` for the acting user's id.

Look-ups are read-only queries, run against the database the case is being run on, right before
the call. When one finds no row the case is *skipped* on that database (reported, not failed), so
a gym's cases can be run against every seed database it has — see :func:`run_tool_suite`.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from rlgym_core import ActingPrincipal, EpisodeConfig, InitialStateRef, Limits, SqlExpect, ToolPolicy, to_iso
from rlgym_core.matching import evaluate_sql_expect, match_fields

from .diff import ChangeTracker, table_hashes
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
    #: The case could not be run on this database (a look-up found no row). Not a failure.
    skipped: bool = False
    reason: str = ""
    #: ``ok`` / error code the call returned, and the arguments it was called with (after look-ups).
    outcome: str = ""
    arguments: dict[str, Any] | None = None

    @property
    def status(self) -> str:
        return "skipped" if self.skipped else ("passed" if self.passed else "failed")

    def __str__(self) -> str:
        if self.skipped:
            return f"{self.case_id} [{self.tool}] skipped: {self.reason}"
        status = "ok" if self.passed else "FAILED"
        return f"{self.case_id} [{self.tool}] {status}" + ("" if self.passed else ": " + "; ".join(self.problems))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.case_id,
            "tool": self.tool,
            "status": self.status,
            "passed": self.passed,
            "skipped": self.skipped,
            "reason": self.reason,
            "problems": self.problems,
            "outcome": self.outcome,
            "arguments": self.arguments,
            "duration_ms": self.duration_ms,
        }


class LookupUnresolved(Exception):
    """A ``$sql`` look-up of a case found no row in the database at hand."""


def _convert_lookup(value: Any, kind: str | None) -> Any:
    if kind is None or value is None:
        return value
    if kind == "string":
        return str(value)
    if kind == "integer":
        return int(value)
    if kind == "number":
        return float(value)
    if kind == "boolean":
        return bool(value) if not isinstance(value, str) else value.strip().lower() in ("1", "true", "yes", "y", "on")
    if kind == "json":
        return json.loads(value) if isinstance(value, str) else value
    raise ValueError(f"unknown look-up conversion {kind!r} (expected string, integer, number, boolean or json)")


def resolve_lookups(value: Any, env: Environment) -> Any:
    """Replace every ``{"$sql": …}`` / ``{"$principal": …}`` inside ``value`` with what it finds."""
    if isinstance(value, list):
        return [resolve_lookups(item, env) for item in value]
    if not isinstance(value, dict):
        return value
    if "$sql" in value and set(value) <= {"$sql", "as", "default", "matches"}:
        sql = str(value["$sql"])
        assert_read_only_sql(sql, env.db.dialect)
        known = {"principal_id": env.principal.user_id}
        rows = env.db.query(sql, {name: known[name] for name in set(_BIND.findall(sql)) if name in known})
        if value.get("matches"):
            # The tool only accepts values of a certain shape (its input schema's pattern): take the
            # first row that has one. A database without such a value cannot exercise this case.
            pattern = re.compile(str(value["matches"]))
            rows = [row for row in rows if (found := next(iter(row.values()))) is not None and pattern.search(str(found))]
        if not rows:
            if "default" in value:
                return value["default"]
            raise LookupUnresolved(f"no {'value of the shape the tool accepts' if value.get('matches') else 'row'} for: {sql}")
        return _convert_lookup(next(iter(rows[0].values())), value.get("as"))
    if "$principal" in value and set(value) <= {"$principal", "as"}:
        field_name = str(value["$principal"])
        found = env.principal.user_id if field_name == "id" else env.principal.record.get(field_name)
        return _convert_lookup(found, value.get("as"))
    return {key: resolve_lookups(item, env) for key, item in value.items()}


def run_tool_case(
    env: Environment, case: dict[str, Any], *, initial_state: InitialStateRef | None = None, principal: ActingPrincipal | None = None
) -> CaseResult:
    """Run one case on a fresh (not yet reset) environment instance.

    ``initial_state`` picks the database the case runs against (default: the gym's default seed).
    ``principal`` is who the case acts as when it does not name a user itself (default: the
    database's default acting user).
    """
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
            acting_principal_override=ActingPrincipal(**case["principal"]) if case.get("principal") else principal,
            tool_policy=ToolPolicy(**(case.get("policy") or {})),
            limits=Limits(max_steps=1000, max_tool_calls=1000),
            validate_outputs=True,
            step_diff=False,
        )
        env.reset(seed=int(case.get("seed", 0)), initial_state=initial_state, episode_config=config)
        try:
            for index, step in enumerate(case.get("setup") or []):
                result = env.step({"tool_name": step["tool"], "arguments": resolve_lookups(step.get("arguments") or {}, env)})
                wire = result.observation.data or {}
                if not wire.get("ok") and not step.get("allow_error"):
                    problems.append(f"setup[{index}] {step['tool']} failed: {wire.get('error')}")
            if problems:
                return CaseResult(case_id, tool, False, problems, _elapsed(started))
            arguments = resolve_lookups(case.get("arguments") or {}, env)
            expect = {**expect, **{key: resolve_lookups(expect[key], env) for key in ("data", "meta", "error_details") if expect.get(key)}}
        except LookupUnresolved as exc:
            return CaseResult(case_id, tool, True, [], _elapsed(started), skipped=True, reason=str(exc))

        definition = env.package.registry.get(tool)
        # "Did the call change anything?" is answered from the tables it wrote to, not by hashing the
        # whole database twice. A freshly reset episode shares its starting hashes with every other
        # episode started from the same initial state.
        before = _hashes_before(env, fresh=not case.get("setup"))
        tracker = ChangeTracker(env.db)
        result = env.step({"tool_name": tool, "arguments": arguments})
        wire = result.observation.data or {}
        changed = tracker.changed(before, env.db)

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

        default_unchanged = (not expect["ok"]) or bool(definition and definition.read_only)
        if expect.get("unchanged", default_unchanged) and changed:
            summary = env.diff_summary().model_dump()
            problems.append(f"state changed although it must not (diff vs. initial state: {summary})")
        if expect.get("unchanged") is False and not changed:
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
        return CaseResult(case_id, tool, False, problems, _elapsed(started))
    outcome = "ok" if wire.get("ok") else str((wire.get("error") or {}).get("code") or "error")
    return CaseResult(case_id, tool, not problems, problems, _elapsed(started), outcome=outcome, arguments=arguments)


#: Per-table hashes of initial states already seen, keyed by the state's own content hash.
_INITIAL_HASHES: dict[str, dict[str, str]] = {}


def _hashes_before(env: Environment, *, fresh: bool) -> dict[str, str]:
    key = env.status.initial_snapshot_hash if fresh else None
    if key and key in _INITIAL_HASHES:
        return _INITIAL_HASHES[key]
    hashes = table_hashes(env.db)
    if key:
        if len(_INITIAL_HASHES) >= 16:
            _INITIAL_HASHES.pop(next(iter(_INITIAL_HASHES)))
        _INITIAL_HASHES[key] = hashes
    return hashes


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
    initial_state: InitialStateRef | None = None,
) -> list[CaseResult]:
    """Run every case of ``package`` (each on its own fresh instance)."""
    results: list[CaseResult] = []
    for case in package.tool_cases():
        if only is not None and case.get("id") not in only:
            continue
        env = env_factory()
        try:
            results.append(run_tool_case(env, case, initial_state=initial_state))
        finally:
            try:
                env.close()
            finally:
                if cleanup is not None:
                    cleanup(env)
    return results


@dataclass
class SuiteReport:
    """Result of running a gym's tool cases against one database."""

    gym_id: str
    gym_version: str
    seed_id: str | None
    results: list[CaseResult] = field(default_factory=list)
    duration_ms: float = 0.0
    error: str | None = None

    @property
    def passed(self) -> int:
        return sum(1 for result in self.results if result.passed and not result.skipped)

    @property
    def failed(self) -> int:
        return sum(1 for result in self.results if not result.passed)

    @property
    def skipped(self) -> int:
        return sum(1 for result in self.results if result.skipped)

    @property
    def ok(self) -> bool:
        return self.error is None and self.failed == 0

    def by_tool(self) -> list[dict[str, Any]]:
        tools: dict[str, dict[str, Any]] = {}
        for result in self.results:
            entry = tools.setdefault(result.tool, {"tool": result.tool, "passed": 0, "failed": 0, "skipped": 0, "status": "passed"})
            entry[result.status] += 1
        for entry in tools.values():
            entry["status"] = "failed" if entry["failed"] else ("passed" if entry["passed"] else "skipped")
        return sorted(tools.values(), key=lambda entry: entry["tool"])

    def to_dict(self, *, cases: bool = True) -> dict[str, Any]:
        tools = self.by_tool()
        data: dict[str, Any] = {
            "gym_id": self.gym_id,
            "gym_version": self.gym_version,
            "seed_id": self.seed_id,
            "ok": self.ok,
            "error": self.error,
            "totals": {
                "cases": len(self.results),
                "passed": self.passed,
                "failed": self.failed,
                "skipped": self.skipped,
                "tools": len(tools),
                "tools_passed": sum(1 for entry in tools if entry["status"] == "passed"),
                "tools_failed": sum(1 for entry in tools if entry["status"] == "failed"),
                "tools_untested": sum(1 for entry in tools if entry["status"] == "skipped"),
            },
            "tools": tools,
            "duration_ms": self.duration_ms,
        }
        if cases:
            data["cases"] = [result.to_dict() for result in self.results]
        return data


def select_cases(package: GymPackage, *, tools: set[str] | None = None, only: set[str] | None = None) -> list[dict[str, Any]]:
    """The package's tool cases, optionally limited to some tools or case ids."""
    return [
        case
        for case in package.tool_cases()
        if (tools is None or case.get("tool") in tools) and (only is None or case.get("id") in only)
    ]


def run_tool_suite(
    package: GymPackage,
    env_factory: Callable[[], Environment],
    *,
    seed_id: str | None = None,
    initial_state: InitialStateRef | None = None,
    cleanup: Callable[[Environment], None] | None = None,
    tools: set[str] | None = None,
    only: set[str] | None = None,
    progress: Callable[[int, int, CaseResult], None] | None = None,
    principal: ActingPrincipal | None = None,
) -> SuiteReport:
    """Run the gym's tool cases against one database and summarise them per tool.

    The database is ``initial_state`` when given (for example
    ``InitialStateRef(type="seed_database", seed_id="europe")``), otherwise the gym's default seed.
    ``seed_id`` is what the report calls that database.
    """
    started = time.perf_counter()
    report = SuiteReport(gym_id=package.id, gym_version=package.version, seed_id=seed_id)
    cases = select_cases(package, tools=tools, only=only)
    for index, case in enumerate(cases, start=1):
        env = env_factory()
        try:
            result = run_tool_case(env, case, initial_state=initial_state, principal=principal)
        finally:
            try:
                env.close()
            finally:
                if cleanup is not None:
                    cleanup(env)
        report.results.append(result)
        if progress is not None:
            progress(index, len(cases), result)
    report.duration_ms = _elapsed(started)
    return report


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
