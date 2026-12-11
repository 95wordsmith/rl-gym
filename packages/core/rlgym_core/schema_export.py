"""Export JSON Schema for every contract: ``python -m rlgym_core.schema_export [out_dir]``."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter

from .episode import Action, EpisodeConfig, Observation, SnapshotRef, StepResult
from .evaluation import EvaluationReport, GymValidationReport, ValidationReport
from .export import TrainingExportRecord
from .manifest import GymManifest, GymView
from .state import SchemaInfo, StateDiff
from .task import TaskDefinition
from .tools import ToolDefinition, ToolResult, ToolsFile
from .trajectory import RunConfigSnapshot, RunOutcome, RunRecord, TrajectoryStep
from .verifiers import Verifier, VerifierResult

#: schema file stem → type
CONTRACTS: dict[str, Any] = {
    "gym_manifest": GymManifest,
    "gym_view": GymView,
    "tool_definition": ToolDefinition,
    "tools_file": ToolsFile,
    "tool_result": ToolResult,
    "verifier": Verifier,
    "verifier_result": VerifierResult,
    "task": TaskDefinition,
    "action": Action,
    "observation": Observation,
    "step_result": StepResult,
    "snapshot_ref": SnapshotRef,
    "episode_config": EpisodeConfig,
    "trajectory_step": TrajectoryStep,
    "run_config_snapshot": RunConfigSnapshot,
    "run_outcome": RunOutcome,
    "run_record": RunRecord,
    "evaluation_report": EvaluationReport,
    "validation_report": ValidationReport,
    "gym_validation_report": GymValidationReport,
    "training_export_record": TrainingExportRecord,
    "state_diff": StateDiff,
    "schema_info": SchemaInfo,
}


def json_schema_for(name: str) -> dict[str, Any]:
    schema = TypeAdapter(CONTRACTS[name]).json_schema()
    schema.setdefault("$schema", "https://json-schema.org/draft/2020-12/schema")
    schema.setdefault("title", name)
    return schema


def export_json_schemas(out_dir: str | Path) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name in CONTRACTS:
        path = out / f"{name}.schema.json"
        path.write_text(json.dumps(json_schema_for(name), indent=2, sort_keys=True) + "\n", encoding="utf-8")
        written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    out_dir = args[0] if args else "schemas"
    for path in export_json_schemas(out_dir):
        print(path)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
