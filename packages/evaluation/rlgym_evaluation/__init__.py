"""Evaluation: verifier engine, reward and reports (spec §9)."""

from .engine import (
    DEFAULT_VERIFIER_TIMEOUT,
    JudgeFn,
    PythonVerifierRunner,
    VerifierContext,
    VerifierUnavailable,
    run_verifier,
    run_verifiers,
)
from .report import (
    build_report,
    episode_params,
    evaluate_episode,
    evaluate_snapshots,
    is_success,
    make_task_evaluator,
    required_passed,
    terminal_score,
)

__all__ = [
    "DEFAULT_VERIFIER_TIMEOUT",
    "JudgeFn",
    "PythonVerifierRunner",
    "VerifierContext",
    "VerifierUnavailable",
    "build_report",
    "episode_params",
    "evaluate_episode",
    "evaluate_snapshots",
    "is_success",
    "make_task_evaluator",
    "required_passed",
    "run_verifier",
    "run_verifiers",
    "terminal_score",
]
