"""Episode interface contracts (spec §3.1)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Protocol, Union, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from .common import Contract, Record
from .manifest import ActingPrincipal
from .task import InitialStateRef, Limits, ShapingConfig, ToolPolicy


class ToolCallAction(Contract):
    type: Literal["tool_call"] = "tool_call"
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    call_id: str | None = None
    #: Set by the agent loop when the model produced arguments that could not be parsed as JSON.
    argument_error: str | None = None


class FinalAnswerAction(Contract):
    type: Literal["final_answer"]
    content: str = ""


#: ``{tool_name, arguments}`` or ``{type: "final_answer", content}``.
Action = Union[FinalAnswerAction, ToolCallAction]
ActionAdapter: TypeAdapter[Action] = TypeAdapter(Action)


def parse_action(value: Any) -> Action:
    if isinstance(value, (ToolCallAction, FinalAnswerAction)):
        return value
    return ActionAdapter.validate_python(value)


class Observation(Record):
    kind: Literal["initial", "tool_result", "final", "system"]
    #: Text rendering handed to the model.
    text: str
    #: Structured JSON (tool result wire form, or environment info for the initial observation).
    data: dict[str, Any] | None = None
    tool_name: str | None = None
    call_id: str | None = None


class TableChangeCounts(Record):
    inserted: int = 0
    updated: int = 0
    deleted: int = 0

    @property
    def total(self) -> int:
        return self.inserted + self.updated + self.deleted


class StateDiffSummary(Record):
    tables: dict[str, TableChangeCounts] = Field(default_factory=dict)
    total_changes: int = 0


class StepInfo(Record):
    step_index: int
    env_time: datetime
    duration_ms: float = 0.0
    tool_name: str | None = None
    tool_status: Literal["ok", "error"] | None = None
    error_code: str | None = None
    shaping_delta: float = 0.0
    shaping_reason: str | None = None
    #: Everything that differs from the start of the episode.
    state_diff: StateDiffSummary | None = None
    #: What this step changed itself.
    step_changes: StateDiffSummary | None = None
    termination_reason: str | None = None
    #: Events emitted by the tool through ``ctx.log``.
    events: list[dict[str, Any]] = Field(default_factory=list)
    #: Contract violations by the gym itself (e.g. output-schema mismatch) — validation mode only.
    gym_bugs: list[str] = Field(default_factory=list)
    steps_used: int = 0
    tool_calls_used: int = 0
    #: Evaluation report (dict form) on the terminal step when the instance has an evaluator.
    evaluation: dict[str, Any] | None = None


class StepResult(Record):
    observation: Observation
    reward: float = 0.0
    terminated: bool = False
    truncated: bool = False
    info: StepInfo


class SnapshotRef(Record):
    snapshot_hash: str
    engine: str = "sqlite"
    gym_id: str | None = None
    gym_version: str | None = None
    size_bytes: int | None = None
    uri: str | None = None


class EpisodeConfig(Contract):
    """Per-episode configuration handed to ``reset``."""

    user_prompt: str | None = None
    initial_time: datetime | None = None
    acting_principal_override: ActingPrincipal | None = None
    limits: Limits = Field(default_factory=Limits)
    tool_policy: ToolPolicy = Field(default_factory=ToolPolicy)
    shaping: ShapingConfig = Field(default_factory=ShapingConfig)
    #: Enable the built-in ``submit_final_answer`` tool.
    enable_submit_tool: bool = False
    #: Validate tool outputs against ``output_schema`` and record violations as gym bugs.
    validate_outputs: bool = False
    #: Include a state-diff summary in every step's ``info``.
    step_diff: bool = True
    #: Truncate when ``step_index`` reaches ``limits.max_steps``. The agent loop counts agent turns
    #: itself (D-15) and turns this off; direct HTTP drivers leave it on.
    enforce_step_limit: bool = True


@runtime_checkable
class GymEnv(Protocol):
    """Uniform episode interface implemented by every gym, built-in or uploaded."""

    def reset(self, *, seed: int, initial_state: InitialStateRef, episode_config: EpisodeConfig) -> Observation: ...

    def step(self, action: Action) -> StepResult: ...

    def state_snapshot(self) -> SnapshotRef: ...

    def close(self) -> None: ...


class EpisodeStatus(BaseModel):
    """Bookkeeping persisted in ``_rlgym_meta`` (D-06)."""

    model_config = ConfigDict(extra="ignore")

    seed: int = 0
    initial_time: datetime
    time_advance_per_step_seconds: int = 1
    step_index: int = 0
    tool_calls: int = 0
    status: Literal["active", "terminated", "truncated", "closed"] = "active"
    termination_reason: str | None = None
    final_answer: str | None = None
    principal: dict[str, Any] = Field(default_factory=dict)
    config: EpisodeConfig = Field(default_factory=EpisodeConfig)
    #: What this episode was started from, as an ``InitialStateRef`` — with "the gym's default" already
    #: replaced by the seed database that was the default at that moment. A plain reset returns to it.
    initial_state: dict[str, Any] | None = None
    initial_snapshot_hash: str | None = None
    final_snapshot_hash: str | None = None
    shaping_total: float = 0.0
    per_step_shaping: list[float] = Field(default_factory=list)
    gym_id: str | None = None
    gym_version: str | None = None
