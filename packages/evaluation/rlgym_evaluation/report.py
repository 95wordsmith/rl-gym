"""Reward computation and the evaluation report (spec §3.2, §9)."""

from __future__ import annotations

import time
from datetime import timedelta
from typing import Any

from rlgym_core import (
    EvaluationReport,
    ShapingConfig,
    StateDiffSummary,
    SuccessCriteria,
    TaskDefinition,
    VerifierResult,
    to_iso,
)
from rlgym_envruntime import DbHandle, EpisodeEvaluator, EpisodeView, GymPackage

from .engine import JudgeFn, PythonVerifierRunner, VerifierContext, run_verifiers


def terminal_score(results: list[VerifierResult]) -> float:
    """Weighted score in [0, 1] over deterministic verifiers. A crashed verifier scores 0."""
    deterministic = [r for r in results if r.deterministic]
    if not deterministic:
        return 0.0
    total = sum(r.weight for r in deterministic)
    if total <= 0:
        return sum(r.score for r in deterministic) / len(deterministic)
    return sum(r.weight * (0.0 if r.error else r.score) for r in deterministic) / total


def required_passed(results: list[VerifierResult]) -> bool:
    return all(r.passed and not r.error for r in results if r.deterministic and r.required)


def is_success(results: list[VerifierResult], criteria: SuccessCriteria, score: float) -> bool:
    deterministic = [r for r in results if r.deterministic]
    if not deterministic:
        return False  # nothing verified → never a success
    by_required = required_passed(results)
    by_score = criteria.threshold is not None and score >= criteria.threshold - 1e-12
    if criteria.mode == "all_required":
        return by_required
    if criteria.mode == "score_threshold":
        return bool(by_score)
    return by_required and bool(by_score)


def build_report(
    task: TaskDefinition,
    results: list[VerifierResult],
    *,
    shaping: ShapingConfig,
    shaping_total: float = 0.0,
    per_step_shaping: list[float] | None = None,
    collateral: list[Any] | None = None,
    state_diff_summary: StateDiffSummary | None = None,
    initial_hash: str | None = None,
    final_hash: str | None = None,
    tool_call_count: int = 0,
    duration_ms: float = 0.0,
) -> EvaluationReport:
    score = round(terminal_score(results), 10)
    collateral = collateral or []
    terminal_delta = shaping.collateral_damage if (shaping.enabled and collateral) else 0.0
    applied_shaping = (shaping_total if shaping.enabled else 0.0) + terminal_delta
    judge_scores = [r.score for r in results if not r.deterministic and not r.error]
    return EvaluationReport(
        success=is_success(results, task.success_criteria, score),
        score=score,
        terminal_reward=score,
        shaped_reward=round(score + applied_shaping, 10),
        required_passed=required_passed(results),
        success_mode=task.success_criteria.mode,
        threshold=task.success_criteria.threshold,
        verifier_results=results,
        has_verifier_errors=any(r.error for r in results),
        collateral_damage=collateral,
        state_diff_summary=state_diff_summary,
        judge_score=(sum(judge_scores) / len(judge_scores)) if judge_scores else None,
        shaping_total=round(applied_shaping, 10),
        per_step_shaping=list(per_step_shaping or []),
        duration_ms=duration_ms,
        tool_call_count=tool_call_count,
        initial_state_hash=initial_hash,
        final_state_hash=final_hash,
    )


def evaluate_snapshots(
    task: TaskDefinition,
    *,
    initial: DbHandle,
    final: DbHandle,
    trajectory: list[dict[str, Any]],
    params: dict[str, Any],
    package: GymPackage | None = None,
    python_runner: PythonVerifierRunner | None = None,
    judge: JudgeFn | None = None,
    final_answer: str | None = None,
    shaping_total: float = 0.0,
    per_step_shaping: list[float] | None = None,
    initial_hash: str | None = None,
    final_hash: str | None = None,
    verifiers: list[Any] | None = None,
) -> EvaluationReport:
    """Run ``task``'s verifiers against two already-open read-only snapshots."""
    started = time.perf_counter()
    ctx = VerifierContext(
        initial=initial,
        final=final,
        trajectory=trajectory,
        task=task,
        params=params,
        package=package,
        python_runner=python_runner,
        judge=judge,
        final_answer=final_answer,
    )
    results = run_verifiers(task.verifiers if verifiers is None else verifiers, ctx)
    return build_report(
        task,
        results,
        shaping=task.reward.shaping,
        shaping_total=shaping_total,
        per_step_shaping=per_step_shaping,
        collateral=ctx.collateral,
        state_diff_summary=ctx.diff.summary,
        initial_hash=initial_hash,
        final_hash=final_hash,
        tool_call_count=len(ctx.tool_calls()),
        duration_ms=round((time.perf_counter() - started) * 1000, 3),
    )


def episode_params(view: EpisodeView) -> dict[str, Any]:
    status = view.status
    end = status.initial_time + timedelta(seconds=status.time_advance_per_step_seconds * status.step_index)
    return {
        "episode_start": to_iso(status.initial_time),
        "episode_end": to_iso(end),
        "principal_id": view.principal.user_id,
        "seed": status.seed,
    }


def evaluate_episode(
    task: TaskDefinition,
    view: EpisodeView,
    *,
    python_runner: PythonVerifierRunner | None = None,
    judge: JudgeFn | None = None,
    verifiers: list[Any] | None = None,
) -> EvaluationReport:
    initial = view.store.open(view.initial_hash)
    try:
        final = view.store.open(view.final_hash)
        try:
            return evaluate_snapshots(
                task,
                initial=initial,
                final=final,
                trajectory=view.trajectory,
                params=episode_params(view),
                package=view.package,
                python_runner=python_runner,
                judge=judge,
                final_answer=view.status.final_answer,
                shaping_total=view.status.shaping_total,
                per_step_shaping=view.status.per_step_shaping,
                initial_hash=view.initial_hash,
                final_hash=view.final_hash,
                verifiers=verifiers,
            )
        finally:
            final.close()
    finally:
        initial.close()


def make_task_evaluator(
    task: TaskDefinition,
    *,
    python_runner: PythonVerifierRunner | None = None,
    judge: JudgeFn | None = None,
) -> EpisodeEvaluator:
    """Evaluator bound to one task, pluggable into ``Environment`` / ``EnvManager.create``."""

    def evaluator(view: EpisodeView) -> EvaluationReport:
        return evaluate_episode(task, view, python_runner=python_runner, judge=judge)

    return evaluator
