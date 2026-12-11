"""Training export record (spec §4.7) — one JSON object per run, one run per line."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ExportFormat = Literal["native", "openai", "anthropic"]


class ExportRewards(BaseModel):
    terminal: float | None = None
    shaped: float | None = None
    success: bool | None = None
    per_step: list[float] = Field(default_factory=list)


class ExportMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")

    seed: int | None = None
    difficulty: str | None = None
    category: str | None = None
    termination: str | None = None
    benchmark: str | None = None
    is_scripted: bool = False
    format: ExportFormat = "native"


class TrainingExportRecord(BaseModel):
    """``messages`` follow the chosen ``metadata.format`` (native ≙ OpenAI-style chat messages)."""

    model_config = ConfigDict(extra="forbid")

    run_id: str
    task_id: str | None = None
    gym: str
    model: str
    #: Anthropic format only: the system prompt is a top-level field there.
    system: str | None = None
    messages: list[dict[str, Any]]
    tools: list[dict[str, Any]] = Field(default_factory=list)
    rewards: ExportRewards
    verifier_results: list[dict[str, Any]] = Field(default_factory=list)
    metadata: ExportMetadata = Field(default_factory=ExportMetadata)
