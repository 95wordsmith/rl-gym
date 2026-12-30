"""Evaluation report and oracle-validation report (spec §9, §10)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .common import Record
from .episode import StateDiffSummary
from .verifiers import VerifierResult


class CollateralFinding(Record):
    verifier_id: str
    table: str
    op: str
    pk: Any | None = None
    columns: list[str] = Field(default_factory=list)
    detail: str = ""


class EvaluationReport(Record):
    success: bool
    #: Weighted deterministic verifier score in [0, 1] — the terminal reward.
    score: float
    terminal_reward: float
    shaped_reward: float
    required_passed: bool
    success_mode: str = "all_required"
    threshold: float | None = None
    verifier_results: list[VerifierResult] = Field(default_factory=list)
    has_verifier_errors: bool = False
    collateral_damage: list[CollateralFinding] = Field(default_factory=list)
    state_diff_summary: StateDiffSummary | None = None
    #: Separately reported, non-deterministic LLM-judge score (never part of success/reward).
    judge_score: float | None = None
    shaping_total: float = 0.0
    per_step_shaping: list[float] = Field(default_factory=list)
    duration_ms: float = 0.0
    tool_call_count: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    estimated_cost: float = 0.0
    initial_state_hash: str | None = None
    final_state_hash: str | None = None


CheckStatus = Literal["pass", "fail", "warn", "skip", "error"]


class ValidationCheck(Record):
    id: str
    label: str
    status: CheckStatus
    blocking: bool = True
    detail: str = ""
    data: dict[str, Any] | None = None


class ValidationReport(Record):
    """Result of the automatic oracle checks. ``valid`` ⇔ no blocking check failed/errored."""

    valid: bool
    checks: list[ValidationCheck] = Field(default_factory=list)
    definition_hash: str | None = None
    gym_ref: str | None = None
    gym_package_hash: str | None = None
    duration_ms: float = 0.0
    #: The oracle solution as it was replayed: every call with the arguments sent and the output the tool
    #: returned, the final state and the verifiers' verdict (``rlgym_agent.validation.golden_run``).
    golden_run: dict[str, Any] | None = None

    def check(self, check_id: str) -> ValidationCheck | None:
        return next((c for c in self.checks if c.id == check_id), None)


class GymValidationReport(Record):
    """Result of validating a whole gym package (spec §17 step 2, §20, ``gymctl validate``)."""

    valid: bool
    gym_id: str | None = None
    version: str | None = None
    package_hash: str | None = None
    checks: list[ValidationCheck] = Field(default_factory=list)
    #: One entry per data-driven tool case: ``{id, tool, passed, problems, duration_ms}``.
    tool_case_results: list[dict[str, Any]] = Field(default_factory=list)
    #: Oracle task id → validation report.
    task_reports: dict[str, ValidationReport] = Field(default_factory=dict)
    #: Row counts, tool / case / task counts.
    stats: dict[str, Any] = Field(default_factory=dict)
    duration_ms: float = 0.0

    def check(self, check_id: str) -> ValidationCheck | None:
        return next((c for c in self.checks if c.id == check_id), None)

    def problems(self) -> list[str]:
        return [f"{c.label}: {c.detail}" for c in self.checks if c.blocking and c.status in ("fail", "error")]
