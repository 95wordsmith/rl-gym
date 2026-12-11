"""Verifier engine (spec §4.4, §9).

Verifiers run after the episode, on read-only handles to the stored initial and final snapshots,
each under its own timeout. A verifier that crashes yields ``error`` (distinct from a fail).
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from rlgym_core import (
    CollateralFinding,
    CompositeVerifier,
    LlmJudgeVerifier,
    PythonVerifier,
    RowChange,
    SqlVerifier,
    StateDiff,
    StateDiffVerifier,
    TaskDefinition,
    ToolOutputVerifier,
    VerifierResult,
)
from rlgym_core.matching import evaluate_sql_expect, match_fields, match_row, matches
from rlgym_envruntime import DbHandle, GymPackage, assert_read_only_sql, compute_diff

DEFAULT_VERIFIER_TIMEOUT = 10.0
_BIND = re.compile(r"(?<!:):([A-Za-z_][A-Za-z0-9_]*)")


class PythonVerifierRunner(Protocol):
    """Runs a Python verifier **inside the sandbox** and returns its normalised result dict."""

    def run_verifier(
        self,
        *,
        code: str,
        entrypoint: str,
        initial_db_path: str,
        final_db_path: str,
        trajectory: list[dict[str, Any]],
        task: dict[str, Any],
        timeout_seconds: float,
    ) -> dict[str, Any]: ...


#: ``(verifier, context) -> (score in [0, 1], explanation)`` — non-deterministic LLM judge.
JudgeFn = Callable[[LlmJudgeVerifier, "VerifierContext"], tuple[float, str]]


class VerifierUnavailable(RuntimeError):
    """The verifier cannot run in this configuration (no sandbox, no judge model)."""


@dataclass
class VerifierContext:
    initial: DbHandle
    final: DbHandle
    trajectory: list[dict[str, Any]]
    task: TaskDefinition
    params: dict[str, Any] = field(default_factory=dict)
    package: GymPackage | None = None
    python_runner: PythonVerifierRunner | None = None
    judge: JudgeFn | None = None
    final_answer: str | None = None
    default_timeout: float = DEFAULT_VERIFIER_TIMEOUT
    _diff: StateDiff | None = None
    collateral: list[CollateralFinding] = field(default_factory=list)

    @property
    def diff(self) -> StateDiff:
        if self._diff is None:
            self._diff = compute_diff(self.initial.db, self.final.db)
        return self._diff

    def tool_calls(self) -> list[dict[str, Any]]:
        return [step for step in self.trajectory if step.get("type") == "tool_call"]


# --------------------------------------------------------------------------- individual verifiers
def _result(verifier: Any, passed: bool, *, score: float | None = None, **kwargs: Any) -> VerifierResult:
    explanation = kwargs.pop("explanation", "")
    if not passed and verifier.failure_message:
        explanation = f"{verifier.failure_message} ({explanation})" if explanation else verifier.failure_message
    return VerifierResult(
        id=verifier.id,
        type=verifier.type,
        description=verifier.description,
        passed=passed,
        score=(1.0 if passed else 0.0) if score is None else max(0.0, min(1.0, score)),
        weight=verifier.weight,
        required=verifier.required,
        explanation=explanation,
        **kwargs,
    )


def _run_sql(verifier: SqlVerifier, ctx: VerifierContext) -> VerifierResult:
    handle = ctx.final if verifier.database == "final" else ctx.initial
    assert_read_only_sql(verifier.query, handle.db.dialect)
    available = {**ctx.params, **verifier.params}
    names = set(_BIND.findall(verifier.query))
    missing = sorted(names - set(available))
    if missing:
        raise ValueError(f"query uses unknown parameter(s): {', '.join(':' + m for m in missing)}")
    handle.set_timeout(verifier.timeout_seconds or ctx.default_timeout)
    try:
        rows = handle.db.query(verifier.query, {name: available[name] for name in names})
    finally:
        handle.set_timeout(None)
    passed, actual, explanation = evaluate_sql_expect(rows, verifier.expect)
    return _result(
        verifier,
        passed,
        expected=verifier.expect.model_dump(exclude_none=True, exclude_defaults=True),
        actual=actual,
        explanation=explanation,
    )


def _run_tool_output(verifier: ToolOutputVerifier, ctx: VerifierContext) -> VerifierResult:
    calls = [call for call in ctx.tool_calls() if call.get("tool_name") == verifier.tool_name]
    total = len(calls)
    if verifier.only_successful:
        calls = [call for call in calls if (call.get("result") or {}).get("ok")]
    if verifier.arguments_match:
        calls = [call for call in calls if not match_fields(call.get("arguments") or {}, verifier.arguments_match)]
    if verifier.result_match:
        calls = [call for call in calls if not match_fields(call.get("result") or {}, verifier.result_match)]
    count = len(calls)
    if verifier.count is not None:
        passed = matches(count, verifier.count)
        expected: dict[str, Any] = {"count": verifier.count}
    else:
        passed = (count >= 1) == bool(verifier.called)
        expected = {"called": bool(verifier.called)}
    if verifier.arguments_match:
        expected["arguments_match"] = verifier.arguments_match
    if verifier.result_match:
        expected["result_match"] = verifier.result_match
    return _result(
        verifier,
        passed,
        expected=expected,
        actual={"matching_calls": count, "total_calls_to_tool": total},
        explanation=f"{count} matching call(s) to {verifier.tool_name} ({total} call(s) in total)",
    )


def _pk_in(pk: Any, allowed: list[Any]) -> bool:
    return any(matches(pk, item) for item in allowed)


def _fields_ok(change: RowChange, fields: dict[str, Any] | None) -> bool:
    if not fields:
        return True
    before = change.before or {}
    after = change.after or {}
    for column, spec in fields.items():
        if change.op == "update" and column not in change.changed_columns:
            return False
        if isinstance(spec, dict) and (set(spec) <= {"from", "to"}) and spec:
            if "from" in spec and not matches(before.get(column), spec["from"]):
                return False
            if "to" in spec and not matches(after.get(column), spec["to"]):
                return False
        elif not matches(after.get(column), spec):
            return False
    return True


def _filtered_changes(verifier: StateDiffVerifier, ctx: VerifierContext) -> list[RowChange]:
    changes: list[RowChange] = []
    for change in ctx.diff.changes:
        if change.table in verifier.ignore_tables:
            continue
        ignored = set(verifier.ignore_columns.get(change.table, []))
        if change.op == "update" and ignored:
            remaining = [c for c in change.changed_columns if c not in ignored]
            if not remaining:
                continue
            change = change.model_copy(update={"changed_columns": remaining})
        changes.append(change)
    return changes


def _run_state_diff(verifier: StateDiffVerifier, ctx: VerifierContext) -> VerifierResult:
    changes = _filtered_changes(verifier, ctx)
    unmet: list[str] = []
    for index, expected in enumerate(verifier.expected_changes):
        matching = [
            change
            for change in changes
            if change.table == expected.table
            and change.op == expected.op
            and (expected.pk is None or matches(change.pk, expected.pk))
            and match_row(change.row, expected.where)
            and _fields_ok(change, expected.fields)
        ]
        want = expected.count if expected.count is not None else {"gte": 1}
        if not matches(len(matching), want):
            description = expected.model_dump(exclude_none=True)
            unmet.append(f"expected_changes[{index}] {description}: found {len(matching)} matching change(s)")

    violations: list[RowChange] = []
    if verifier.allowed_changes is not None:
        for change in changes:
            covered = any(
                rule.table == change.table
                and change.op in rule.ops
                and (rule.pk is None or _pk_in(change.pk, rule.pk))
                and match_row(change.row, rule.where)
                and (change.op != "update" or rule.columns is None or set(change.changed_columns) <= set(rule.columns))
                for rule in verifier.allowed_changes
            )
            if not covered:
                violations.append(change)
        for change in violations:
            ctx.collateral.append(
                CollateralFinding(
                    verifier_id=verifier.id,
                    table=change.table,
                    op=change.op,
                    pk=change.pk,
                    columns=change.changed_columns,
                    detail=f"{change.op} on {change.table} {change.pk!r} is outside the allowed changes",
                )
            )

    parts = len(verifier.expected_changes) + (1 if verifier.allowed_changes is not None else 0)
    satisfied = (len(verifier.expected_changes) - len(unmet)) + (1 if verifier.allowed_changes is not None and not violations else 0)
    passed = not unmet and not violations
    notes: list[str] = []
    if unmet:
        notes.append("unmet: " + " | ".join(unmet))
    if violations:
        preview = ", ".join(f"{v.op} {v.table}:{v.pk}" + (f" [{', '.join(v.changed_columns)}]" if v.changed_columns else "") for v in violations[:8])
        notes.append(f"{len(violations)} change(s) outside the allowed set: {preview}")
    expected_dump: dict[str, Any] = {}
    if verifier.expected_changes:
        expected_dump["expected_changes"] = [e.model_dump(exclude_none=True) for e in verifier.expected_changes]
    if verifier.allowed_changes is not None:
        expected_dump["allowed_changes"] = [a.model_dump(exclude_none=True) for a in verifier.allowed_changes]
    return _result(
        verifier,
        passed,
        score=(satisfied / parts) if parts else 1.0,
        expected=expected_dump,
        actual={
            "changes": ctx.diff.summary.model_dump(),
            "violations": [
                {"table": v.table, "op": v.op, "pk": v.pk, "changed_columns": v.changed_columns} for v in violations[:25]
            ],
        },
        explanation="; ".join(notes) if notes else "all expected changes present and no change outside the allowed set",
    )


def _run_composite(verifier: CompositeVerifier, ctx: VerifierContext) -> VerifierResult:
    children = [run_verifier(child, ctx) for child in verifier.verifiers]
    passed_count = sum(1 for child in children if child.passed)
    errors = [child for child in children if child.error]
    if verifier.op == "all_of":
        passed = passed_count == len(children)
        weights = [child.weight for child in children]
        total = sum(weights)
        score = sum(c.weight * c.score for c in children) / total if total else sum(c.score for c in children) / len(children)
    elif verifier.op == "any_of":
        passed = passed_count >= 1
        score = max(child.score for child in children)
    elif verifier.op == "n_of":
        assert verifier.n is not None
        passed = passed_count >= verifier.n
        score = min(1.0, passed_count / verifier.n)
    else:  # not
        passed = not children[0].passed and not errors
        score = 1.0 if passed else 0.0
    result = _result(
        verifier,
        passed,
        score=score,
        expected={"op": verifier.op, **({"n": verifier.n} if verifier.n else {})},
        actual={"passed": passed_count, "total": len(children)},
        explanation=f"{verifier.op}: {passed_count} of {len(children)} nested verifier(s) passed",
    )
    result.children = children
    result.deterministic = all(child.deterministic for child in children)
    if errors:
        result.error = "; ".join(f"{child.id}: {child.error}" for child in errors)
        if verifier.op != "any_of" or not passed:
            result.passed = False
    return result


def _public_task(task: TaskDefinition) -> dict[str, Any]:
    return task.model_dump(mode="json", exclude={"verifiers", "oracle_solution"})


def _run_python(verifier: PythonVerifier, ctx: VerifierContext) -> VerifierResult:
    if ctx.python_runner is None:
        raise VerifierUnavailable("Python verifiers run only in the sandbox, and no sandbox is configured")
    if verifier.code:
        code = verifier.code
    else:
        if ctx.package is None:
            raise VerifierUnavailable("verifier references a source file but no gym package is available")
        code = ctx.package.verifier_source(verifier.source or "")
    if ctx.initial.path is None or ctx.final.path is None:
        raise VerifierUnavailable("Python verifiers need file-backed snapshots")
    outcome = ctx.python_runner.run_verifier(
        code=code,
        entrypoint=verifier.entrypoint,
        initial_db_path=str(ctx.initial.path),
        final_db_path=str(ctx.final.path),
        trajectory=ctx.trajectory,
        task=_public_task(ctx.task),
        timeout_seconds=verifier.timeout_seconds or ctx.default_timeout,
    )
    return _result(
        verifier,
        bool(outcome.get("passed")),
        score=float(outcome.get("score", 1.0 if outcome.get("passed") else 0.0)),
        expected=outcome.get("expected"),
        actual=outcome.get("actual"),
        explanation=str(outcome.get("explanation") or ""),
    )


def _run_judge(verifier: LlmJudgeVerifier, ctx: VerifierContext) -> VerifierResult:
    if ctx.judge is None:
        raise VerifierUnavailable("no judge model is configured for llm_judge verifiers")
    score, explanation = ctx.judge(verifier, ctx)
    result = _result(
        verifier,
        score >= verifier.pass_threshold,
        score=score,
        expected={"pass_threshold": verifier.pass_threshold},
        actual={"judge_score": score},
        explanation=explanation,
    )
    result.deterministic = False
    result.required = False
    return result


_RUNNERS: dict[str, Callable[[Any, VerifierContext], VerifierResult]] = {
    "sql": _run_sql,
    "tool_output": _run_tool_output,
    "state_diff": _run_state_diff,
    "composite": _run_composite,
    "python": _run_python,
    "llm_judge": _run_judge,
}


def run_verifier(verifier: Any, ctx: VerifierContext) -> VerifierResult:
    started = time.perf_counter()
    try:
        result = _RUNNERS[verifier.type](verifier, ctx)
    except Exception as exc:  # noqa: BLE001 - a crashing verifier is reported, never raised
        message = str(exc).strip() or type(exc).__name__
        if "interrupted" in message.lower():
            message = f"verifier timed out after {verifier.timeout_seconds or ctx.default_timeout:g}s"
        result = VerifierResult(
            id=verifier.id,
            type=verifier.type,
            description=verifier.description,
            passed=False,
            score=0.0,
            weight=verifier.weight,
            required=verifier.required if verifier.type != "llm_judge" else False,
            explanation="The verifier itself failed to run; this is not a task failure signal.",
            error=f"{type(exc).__name__}: {message}",
            deterministic=verifier.type != "llm_judge",
        )
    result.duration_ms = round((time.perf_counter() - started) * 1000, 3)
    return result


def run_verifiers(verifiers: list[Any], ctx: VerifierContext) -> list[VerifierResult]:
    return [run_verifier(verifier, ctx) for verifier in verifiers]
