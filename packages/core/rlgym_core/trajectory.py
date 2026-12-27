"""Trajectory and run record (spec §4.6)."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import Field

from .common import Record
from .episode import StateDiffSummary
from .verifiers import VerifierResult


class StepType(str, Enum):
    system_event = "system_event"
    #: What a person wrote. Only in chat sessions: a run has exactly one prompt, kept in its configuration.
    user_message = "user_message"
    agent_message = "agent_message"
    tool_call = "tool_call"
    tool_result = "tool_result"
    error = "error"


class TerminationReason(str, Enum):
    final_answer = "final_answer"
    max_steps = "max_steps"
    max_tool_calls = "max_tool_calls"
    timeout = "timeout"
    token_limit = "token_limit"
    cancelled = "cancelled"
    error = "error"
    #: Extension (D-17): graceful stop requested by a user; the run is still evaluated.
    stopped = "stopped"


TRUNCATION_REASONS = frozenset(
    {TerminationReason.max_steps, TerminationReason.max_tool_calls, TerminationReason.timeout, TerminationReason.token_limit}
)


class RunStatus(str, Enum):
    queued = "queued"
    running = "running"
    paused = "paused"
    succeeded = "succeeded"
    failed = "failed"
    error = "error"
    cancelled = "cancelled"
    timed_out = "timed_out"


TERMINAL_RUN_STATUSES = frozenset(
    {RunStatus.succeeded, RunStatus.failed, RunStatus.error, RunStatus.cancelled, RunStatus.timed_out}
)


class TrajectoryStep(Record):
    """One observable event. ``step`` is the agent turn; ``seq`` orders events within the run."""

    seq: int = 0
    step: int = 0
    timestamp: datetime
    type: StepType
    content: str | None = None
    tool_name: str | None = None
    tool_call_id: str | None = None
    arguments: dict[str, Any] | None = None
    result: dict[str, Any] | None = None
    status: str | None = None
    duration_ms: float | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    provider_response_id: str | None = None
    reward_shaping_delta: float | None = None
    #: Provider-supplied reasoning summary (verbatim). Never fabricated.
    reasoning_summary: str | None = None
    #: Frozen environment clock at this step.
    env_time: datetime | None = None
    #: Extra structured payload for system events (limits, state diff, …).
    data: dict[str, Any] | None = None


class ModelConfigSnapshot(Record):
    model_ref: str | None = None
    display_name: str
    provider: str
    model_id: str
    resolved_version: str | None = None
    endpoint: str | None = None
    temperature: float | None = None
    max_output_tokens: int | None = None
    timeout_seconds: float | None = None
    context_window: int | None = None
    extra_params: dict[str, Any] = Field(default_factory=dict)
    tool_mode: str = "auto"
    effective_tool_mode: str | None = None
    #: Why the effective mode differs from native although the model supports it (too many tools).
    tool_mode_note: str | None = None
    price_input_per_million: float = 0.0
    price_output_per_million: float = 0.0
    is_scripted: bool = False


class GymSnapshotInfo(Record):
    id: str
    version: str
    manifest_hash: str
    package_hash: str


class RunConfigSnapshot(Record):
    """Frozen configuration: everything needed to reproduce the run's *configuration*."""

    task: dict[str, Any]
    model: ModelConfigSnapshot
    gym: GymSnapshotInfo
    system_message_assembled: str
    user_prompt: str
    tools_exposed: list[dict[str, Any]] = Field(default_factory=list)
    initial_state_hash: str | None = None
    verifier_hashes: dict[str, str] = Field(default_factory=dict)
    seed: int = 0
    frozen_at: datetime | None = None
    reproducibility_note: str = (
        "Runs against hosted model APIs are reproducible in configuration (pinned model id, sampling "
        "parameters, recorded provider response ids), not bit-for-bit."
    )


class RunOutcome(Record):
    termination_reason: TerminationReason
    final_answer: str | None = None
    terminal_reward: float | None = None
    shaped_reward: float | None = None
    success: bool | None = None
    evaluated: bool = False
    verifier_results: list[VerifierResult] = Field(default_factory=list)
    state_diff_summary: StateDiffSummary | None = None
    initial_state_hash: str | None = None
    final_state_hash: str | None = None
    steps: int = 0
    tool_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    estimated_cost: float = 0.0
    duration_ms: float = 0.0
    parse_errors: int = 0
    model_retries: int = 0
    per_step_shaping: list[float] = Field(default_factory=list)
    error: dict[str, Any] | None = None


class RunRecord(Record):
    run_id: str
    is_scripted: bool = False
    config: RunConfigSnapshot
    steps: list[TrajectoryStep] = Field(default_factory=list)
    outcome: RunOutcome | None = None
