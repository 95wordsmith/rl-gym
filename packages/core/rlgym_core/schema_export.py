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
from .sft import SftSettings, SftTurn, sft_export_schema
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
    "sft_turn": SftTurn,
    "sft_settings": SftSettings,
    "state_diff": StateDiff,
    "schema_info": SchemaInfo,
}


#: Schemas that are written by hand, because a key of theirs has a name that is a setting: the lines of an
#: SFT export, here with the thinking under its default name. schema file stem → the function that builds it
DOCUMENTS: dict[str, Any] = {
    "sft_export_openai": lambda: sft_export_schema("openai"),
    "sft_export_sharegpt": lambda: sft_export_schema("sharegpt"),
}

#: Every schema file that is written, in order.
SCHEMA_NAMES: list[str] = [*CONTRACTS, *DOCUMENTS]


def json_schema_for(name: str) -> dict[str, Any]:
    if name in DOCUMENTS:
        return DOCUMENTS[name]()
    schema = TypeAdapter(CONTRACTS[name]).json_schema()
    schema.setdefault("$schema", "https://json-schema.org/draft/2020-12/schema")
    schema.setdefault("title", name)
    return schema


def export_json_schemas(out_dir: str | Path) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name in SCHEMA_NAMES:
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
