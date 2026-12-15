"""Task definition (spec §4.5)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator

from .common import Contract, ensure_utc
from .manifest import ActingPrincipal
from .verifiers import StateDiffVerifier, Verifier, iter_verifiers

Difficulty = Literal["easy", "medium", "hard"]
ValidationStatus = Literal["draft", "validated", "invalid"]
InitialStateType = Literal["gym_default", "seed_database", "snapshot", "uploaded_database", "previous_run_final_state"]


class GymRef(Contract):
    id: str
    version: str | None = None


class InitialStateRef(Contract):
    type: InitialStateType = "gym_default"
    #: ``seed_database``: one of the gym's named seed databases (built-in or uploaded).
    seed_id: str | None = None
    snapshot_id: str | None = None
    database_id: str | None = None
    run_id: str | None = None

    @model_validator(mode="after")
    def _check(self) -> InitialStateRef:
        needed = {"seed_database": "seed_id", "snapshot": "snapshot_id", "uploaded_database": "database_id", "previous_run_final_state": "run_id"}
        field = needed.get(self.type)
        if field and not getattr(self, field):
            raise ValueError(f"initial_state.type={self.type!r} requires {field!r}")
        return self


class EpisodeSettings(Contract):
    seed: int = 0
    #: Overrides the gym manifest's frozen start time.
    initial_time: datetime | None = None

    @field_validator("initial_time")
    @classmethod
    def _utc(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value) if value else value


class Limits(Contract):
    max_steps: int = Field(30, ge=1, le=1000)
    max_tool_calls: int = Field(40, ge=0, le=5000)
    max_seconds: float = Field(300, gt=0, le=86400)
    max_tokens: int = Field(100_000, ge=1)


class ToolPolicy(Contract):
    allow_writes: bool = True
    #: ``null`` → every tool of the gym; otherwise only these.
    allowed_tools: list[str] | None = None
    denied_tools: list[str] = Field(default_factory=list)
    #: With ``allow_writes=false``: ``hide`` removes write tools, ``block`` keeps them and answers ``WRITE_DISABLED``.
    write_block_mode: Literal["hide", "block"] = "block"


class RetryPolicy(Contract):
    model_retries: int = Field(3, ge=0, le=20)
    backoff: Literal["exponential", "fixed", "none"] = "exponential"
    base_delay_seconds: float = Field(1.0, ge=0)
    max_delay_seconds: float = Field(30.0, ge=0)


class ShapingConfig(Contract):
    enabled: bool = False
    invalid_args: float = Field(-0.02, le=0)
    tool_error: float = Field(-0.01, le=0)
    forbidden_action: float = Field(-0.1, le=0)
    #: Applied once at episode end when the collateral-damage check fails.
    collateral_damage: float = Field(-0.2, le=0)


class RewardConfig(Contract):
    shaping: ShapingConfig = Field(default_factory=ShapingConfig)


class SuccessCriteria(Contract):
    mode: Literal["all_required", "score_threshold", "both"] = "all_required"
    threshold: float | None = Field(None, ge=0, le=1)

    @model_validator(mode="after")
    def _check(self) -> SuccessCriteria:
        if self.mode in ("score_threshold", "both") and self.threshold is None:
            raise ValueError(f"success_criteria.mode={self.mode!r} requires a threshold")
        return self


class SamplingOverrides(Contract):
    temperature: float | None = Field(None, ge=0, le=2)
    max_output_tokens: int | None = Field(None, ge=1)


class OracleAction(Contract):
    """One scripted step. String arguments may reference earlier results: ``${steps.0.data.ticket.id}``."""

    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class TaskDefinition(Contract):
    id: str | None = None
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    category: str = "general"
    difficulty: Difficulty = "medium"
    tags: list[str] = Field(default_factory=list)
    benchmark: str | None = None
    gym: GymRef
    system_message: str = ""
    system_message_template_id: str | None = None
    user_prompt: str = Field(min_length=1)
    initial_state: InitialStateRef = Field(default_factory=InitialStateRef)
    acting_principal_override: ActingPrincipal | None = None
    episode: EpisodeSettings = Field(default_factory=EpisodeSettings)
    limits: Limits = Field(default_factory=Limits)
    tool_policy: ToolPolicy = Field(default_factory=ToolPolicy)
    retry_policy: RetryPolicy = Field(default_factory=RetryPolicy)
    stop_on_completion: bool = True
    reward: RewardConfig = Field(default_factory=RewardConfig)
    sampling: SamplingOverrides = Field(default_factory=SamplingOverrides)
    verifiers: list[Verifier] = Field(default_factory=list)
    success_criteria: SuccessCriteria = Field(default_factory=SuccessCriteria)
    oracle_solution: list[OracleAction] | None = None
    #: Explicit acknowledgement that the default collateral-damage check was removed (§10.4).
    collateral_check_waived: bool = False
    validation_status: ValidationStatus = "draft"

    @model_validator(mode="after")
    def _unique_verifier_ids(self) -> TaskDefinition:
        seen: set[str] = set()
        for verifier in iter_verifiers(self.verifiers):
            if verifier.id in seen:
                raise ValueError(f"duplicate verifier id {verifier.id!r}")
            seen.add(verifier.id)
        return self

    def collateral_verifiers(self) -> list[StateDiffVerifier]:
        return [v for v in iter_verifiers(self.verifiers) if isinstance(v, StateDiffVerifier) and v.is_collateral_check]

    def definition_hash(self) -> str:
        """Hash of everything that affects validation (used to detect stale validations)."""
        from .common import content_hash

        payload = self.model_dump(mode="json", exclude={"validation_status", "id", "name", "description", "tags"})
        return content_hash(payload)


def default_collateral_verifier() -> StateDiffVerifier:
    """The collateral-damage check every new task starts with: nothing may change until the author allows it."""
    return StateDiffVerifier(
        id="no_collateral_damage",
        type="state_diff",
        description="No changes outside the set this task is allowed to make.",
        required=True,
        weight=1.0,
        allowed_changes=[],
        failure_message="The agent changed records outside the allowed set (collateral damage).",
    )
