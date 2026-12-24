"""Valid, non-default sample payloads for every contract model exported by ``rlgym_core``.

Shared by the round-trip, unknown-field and JSON-Schema test modules of this directory.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import rlgym_core as core
from pydantic import BaseModel

REPO_ROOT = Path(__file__).resolve().parents[3]
HELPDESK_DIR = REPO_ROOT / "packages" / "gyms" / "helpdesk"
FAULTY_DIR = REPO_ROOT / "tests" / "fixtures" / "gyms" / "faulty"
REAL_GYM_DIRS = {"helpdesk": HELPDESK_DIR, "faulty": FAULTY_DIR}


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def oracle_task_files() -> list[Path]:
    """Oracle task files of the reference gym and the fixture gym (parametrisation helper)."""
    return sorted(HELPDESK_DIR.glob("tests/oracle_tasks/*.json")) + sorted(FAULTY_DIR.glob("tests/oracle_tasks/*.json"))


HASH_A = "a" * 64
HASH_B = "b" * 64
TIME = "2026-01-02T03:04:05Z"

SQL_VERIFIER: dict[str, Any] = {
    "id": "v_sql",
    "type": "sql",
    "description": "Counts rows written during the episode.",
    "required": True,
    "weight": 2.0,
    "failure_message": "nothing was written",
    "timeout_seconds": 5.0,
    "query": "SELECT COUNT(*) AS n FROM notes WHERE updated_at >= :episode_start AND owner_id = :owner",
    "expect": {"row_count": {"gte": 1}, "values": {"n": 1}, "rows": "all"},
    "database": "initial",
    "params": {"owner": "user_1"},
}
PYTHON_VERIFIER: dict[str, Any] = {"id": "v_py", "type": "python", "source": "note_is_archived.py", "entrypoint": "verify"}
TOOL_OUTPUT_VERIFIER: dict[str, Any] = {
    "id": "v_tool",
    "type": "tool_output",
    "tool_name": "get_note",
    "count": {"gte": 1},
    "arguments_match": {"note_id": "N-001"},
    "result_match": {"data.note.status": "active"},
    "only_successful": False,
}
STATE_DIFF_VERIFIER: dict[str, Any] = {
    "id": "v_diff",
    "type": "state_diff",
    "expected_changes": [
        {
            "table": "notes",
            "op": "update",
            "count": 1,
            "pk": "N-001",
            "where": {"status": "active"},
            "fields": {"status": {"from": "draft", "to": "active"}},
        }
    ],
    "allowed_changes": [
        {"table": "notes", "ops": ["update"], "pk": ["N-001"], "columns": ["status"], "where": {"owner_id": "user_1"}}
    ],
    "ignore_tables": ["note_log"],
    "ignore_columns": {"notes": ["updated_at"]},
}
JUDGE_VERIFIER: dict[str, Any] = {
    "id": "v_judge",
    "type": "llm_judge",
    "rubric": "Is the final answer polite and complete?",
    "model_id": "judge-model",
    "pass_threshold": 0.5,
    "weight": 0.0,
}
COMPOSITE_VERIFIER: dict[str, Any] = {
    "id": "v_composite",
    "type": "composite",
    "op": "n_of",
    "n": 1,
    "verifiers": [
        {**SQL_VERIFIER, "id": "v_nested_sql"},
        {
            "id": "v_nested_not",
            "type": "composite",
            "op": "not",
            "verifiers": [{**TOOL_OUTPUT_VERIFIER, "id": "v_nested_tool"}],
        },
    ],
}
VERIFIERS_BY_TYPE: dict[str, dict[str, Any]] = {
    "sql": SQL_VERIFIER,
    "python": PYTHON_VERIFIER,
    "tool_output": TOOL_OUTPUT_VERIFIER,
    "state_diff": STATE_DIFF_VERIFIER,
    "composite": COMPOSITE_VERIFIER,
    "llm_judge": JUDGE_VERIFIER,
}

LIMITS = {"max_steps": 7, "max_tool_calls": 9, "max_seconds": 60.5, "max_tokens": 1234}
TOOL_POLICY = {"allow_writes": False, "allowed_tools": ["get_note"], "denied_tools": ["crash"], "write_block_mode": "hide"}
SHAPING = {"enabled": True, "invalid_args": -0.5, "tool_error": -0.25, "forbidden_action": -1.0, "collateral_damage": -2.0}
ACTING_PRINCIPAL = {"user_ref": "users:user_2", "role": "viewer"}
EPISODE_CONFIG: dict[str, Any] = {
    "user_prompt": "Archive the agenda.",
    "initial_time": TIME,
    "acting_principal_override": ACTING_PRINCIPAL,
    "limits": LIMITS,
    "tool_policy": TOOL_POLICY,
    "shaping": SHAPING,
    "enable_submit_tool": True,
    "validate_outputs": True,
    "step_diff": False,
    "enforce_step_limit": False,
}
TASK: dict[str, Any] = {
    "id": "task_1",
    "name": "Archive the agenda",
    "description": "A sample task.",
    "category": "housekeeping",
    "difficulty": "hard",
    "tags": ["a", "b"],
    "benchmark": "smoke",
    "gym": {"id": "faulty", "version": "0.1.0"},
    "system_message": "You are careful.",
    "system_message_template_id": "tpl_1",
    "user_prompt": "Archive the agenda.",
    "initial_state": {"type": "snapshot", "snapshot_id": HASH_A},
    "acting_principal_override": ACTING_PRINCIPAL,
    "episode": {"seed": 11, "initial_time": TIME},
    "limits": LIMITS,
    "tool_policy": TOOL_POLICY,
    "retry_policy": {"model_retries": 5, "backoff": "fixed", "base_delay_seconds": 0.5, "max_delay_seconds": 4.0},
    "stop_on_completion": False,
    "reward": {"shaping": SHAPING},
    "sampling": {"temperature": 0.3, "max_output_tokens": 256},
    "verifiers": [SQL_VERIFIER, PYTHON_VERIFIER, TOOL_OUTPUT_VERIFIER, STATE_DIFF_VERIFIER, COMPOSITE_VERIFIER, JUDGE_VERIFIER],
    "success_criteria": {"mode": "both", "threshold": 0.8},
    "oracle_solution": [{"tool_name": "update_note", "arguments": {"note_id": "${steps.0.data.notes.0.id}", "status": "archived"}}],
    "collateral_check_waived": True,
    "validation_status": "validated",
}
TOOL_DEFINITION: dict[str, Any] = {
    "name": "get_note",
    "description": "Fetch one note by id.",
    "input_schema": {"type": "object", "properties": {"note_id": {"type": "string"}}, "required": ["note_id"], "additionalProperties": False},
    "output_schema": {"type": "object", "properties": {"note": {"$ref": "#/definitions/Note"}}},
    "read_only": True,
    "permissions": ["notes:read"],
    "idempotent": True,
    "paginated": True,
    "examples": [{"input": {"note_id": "N-001"}, "output_summary": "The welcome note."}],
}
MANIFEST: dict[str, Any] = {
    "schema_version": "1.0",
    "id": "sample_gym",
    "name": "Sample gym",
    "version": "1.2.3-rc.1",
    "description": "A sample manifest.",
    "domain": "testing",
    "author": "Somebody",
    "license": "MIT",
    "runtime": {"language": "python", "python_version": "3.12", "entrypoint": "tools/main.py", "dependencies": ["requests==2.0"]},
    "database": {
        "engine": "sqlite",
        "schema": "database/schema.sql",
        "migrations": "migrations",
        "seed": "seed/generate.py",
        "required_tables": ["users"],
    },
    "environment": {
        "initial_time": TIME,
        "time_advance_per_step_seconds": 30,
        "acting_principal": ACTING_PRINCIPAL,
        "init_script": "environment/init.py",
        "instructions": "environment/INSTRUCTIONS.md",
        "roles": {"viewer": ["notes:read"], "admin": ["*"]},
        "views": "environment/views.json",
    },
    "tools": "tools/tools.json",
    "verifiers": "verifiers/",
    "oracle_tasks": "tests/oracle_tasks/",
    "docs": "docs/README.md",
    "limits": {"max_tool_output_chars": 500, "default_page_size": 7, "max_page_size": 70},
}
TABLE_COUNTS = {"inserted": 1, "updated": 2, "deleted": 3}
DIFF_SUMMARY = {"tables": {"notes": TABLE_COUNTS}, "total_changes": 6}
OBSERVATION = {"kind": "tool_result", "text": '{"ok":true}', "data": {"ok": True}, "tool_name": "get_note", "call_id": "call_1"}
STEP_INFO: dict[str, Any] = {
    "step_index": 3,
    "env_time": TIME,
    "duration_ms": 1.5,
    "tool_name": "get_note",
    "tool_status": "error",
    "error_code": "NOT_FOUND",
    "shaping_delta": -0.01,
    "shaping_reason": "tool_error",
    "state_diff": DIFF_SUMMARY,
    "step_changes": DIFF_SUMMARY,
    "termination_reason": "final_answer",
    "events": [{"event": "audit", "table": "note_log"}],
    "gym_bugs": ["get_note: output does not match output_schema"],
    "steps_used": 4,
    "tool_calls_used": 4,
    "evaluation": {"success": True},
}
VERIFIER_RESULT: dict[str, Any] = {
    "id": "v_composite",
    "type": "composite",
    "description": "any of",
    "passed": True,
    "score": 0.5,
    "weight": 2.0,
    "required": False,
    "expected": {"n": 1},
    "actual": {"n": 1},
    "explanation": "1 of 2 nested verifiers passed",
    "duration_ms": 0.25,
    "error": None,
    "deterministic": True,
    "children": [{"id": "v_nested_sql", "type": "sql", "passed": False, "score": 0.0, "error": "boom", "deterministic": False}],
}
VALIDATION_CHECK = {"id": "solvable", "label": "Oracle reaches 1.0", "status": "warn", "blocking": False, "detail": "ok", "data": {"reward": 1.0}}
VALIDATION_REPORT: dict[str, Any] = {
    "valid": True,
    "checks": [VALIDATION_CHECK],
    "definition_hash": HASH_A,
    "gym_ref": "faulty@0.1.0",
    "gym_package_hash": HASH_B,
    "duration_ms": 12.5,
}
EVALUATION_REPORT: dict[str, Any] = {
    "success": False,
    "score": 0.5,
    "terminal_reward": 0.5,
    "shaped_reward": 0.3,
    "required_passed": False,
    "success_mode": "both",
    "threshold": 0.8,
    "verifier_results": [VERIFIER_RESULT],
    "has_verifier_errors": True,
    "collateral_damage": [
        {"verifier_id": "v_diff", "table": "notes", "op": "update", "pk": "N-002", "columns": ["title"], "detail": "update of notes N-002"}
    ],
    "state_diff_summary": DIFF_SUMMARY,
    "judge_score": 0.9,
    "shaping_total": -0.2,
    "per_step_shaping": [0.0, -0.2],
    "duration_ms": 3.5,
    "tool_call_count": 2,
    "tokens_in": 10,
    "tokens_out": 20,
    "estimated_cost": 0.001,
    "initial_state_hash": HASH_A,
    "final_state_hash": HASH_B,
}
TOOL_CALL = {"id": "call_1", "name": "get_note", "arguments": {"note_id": "N-001"}, "parse_error": "bad json"}
MESSAGE: dict[str, Any] = {
    "role": "assistant",
    "content": "Looking it up.",
    "tool_calls": [TOOL_CALL],
    "tool_call_id": "call_0",
    "name": "get_note",
    "reasoning_summary": "Need the note first.",
    "provider_state": {"signature": "abc"},
}
USAGE = {"tokens_in": 12, "tokens_out": 34, "reported": False}
MODEL_CONFIG: dict[str, Any] = {
    "id": "model_1",
    "display_name": "Sample model",
    "provider": "openai_compatible",
    "model_identifier": "sample-1",
    "endpoint": "http://localhost:9/v1",
    "api_key": "sk-sample",
    "context_window": 8000,
    "temperature": 0.2,
    "max_output_tokens": 512,
    "timeout_seconds": 30.0,
    "extra_params": {"top_p": 0.9},
    "pricing": {"input_per_million": 1.5, "output_per_million": 6.0},
    "tool_mode": "react",
}
MODEL_SNAPSHOT: dict[str, Any] = {
    "model_ref": "model_1",
    "display_name": "Sample model",
    "provider": "openai_compatible",
    "model_id": "sample-1",
    "resolved_version": "sample-1-2026",
    "endpoint": "http://localhost:9/v1",
    "temperature": 0.2,
    "max_output_tokens": 512,
    "timeout_seconds": 30.0,
    "context_window": 8000,
    "extra_params": {"top_p": 0.9},
    "tool_mode": "react",
    "effective_tool_mode": "react",
    "price_input_per_million": 1.5,
    "price_output_per_million": 6.0,
    "is_scripted": True,
}
GYM_SNAPSHOT = {"id": "faulty", "version": "0.1.0", "manifest_hash": HASH_A, "package_hash": HASH_B}
RUN_CONFIG: dict[str, Any] = {
    "task": TASK,
    "model": MODEL_SNAPSHOT,
    "gym": GYM_SNAPSHOT,
    "system_message_assembled": "You are careful.\n\nEnvironment rules…",
    "user_prompt": "Archive the agenda.",
    "tools_exposed": [{"name": "get_note", "description": "Fetch one note.", "input_schema": {"type": "object"}}],
    "initial_state_hash": HASH_A,
    "verifier_hashes": {"v_sql": HASH_B},
    "seed": 11,
    "frozen_at": TIME,
    "reproducibility_note": "configuration only",
}
TRAJECTORY_STEP: dict[str, Any] = {
    "seq": 4,
    "step": 2,
    "timestamp": TIME,
    "type": "tool_result",
    "content": '{"ok":true}',
    "tool_name": "get_note",
    "tool_call_id": "call_1",
    "arguments": {"note_id": "N-001"},
    "result": {"ok": True, "data": {}},
    "status": "ok",
    "duration_ms": 2.5,
    "tokens_in": 5,
    "tokens_out": 6,
    "provider_response_id": "resp_1",
    "reward_shaping_delta": -0.01,
    "reasoning_summary": "summary",
    "env_time": TIME,
    "data": {"gym_bugs": []},
}
RUN_OUTCOME: dict[str, Any] = {
    "termination_reason": "max_steps",
    "final_answer": "done",
    "terminal_reward": 0.5,
    "shaped_reward": 0.3,
    "success": False,
    "evaluated": True,
    "verifier_results": [VERIFIER_RESULT],
    "state_diff_summary": DIFF_SUMMARY,
    "initial_state_hash": HASH_A,
    "final_state_hash": HASH_B,
    "steps": 3,
    "tool_calls": 2,
    "tokens_in": 10,
    "tokens_out": 20,
    "estimated_cost": 0.001,
    "duration_ms": 55.5,
    "parse_errors": 1,
    "model_retries": 2,
    "per_step_shaping": [0.0, -0.2],
    "error": {"type": "ModelError", "message": "boom"},
}
COLUMN = {"name": "id", "type": "TEXT", "nullable": False, "primary_key": True, "default": "'x'"}
TABLE_INFO: dict[str, Any] = {
    "name": "notes",
    "columns": [COLUMN],
    "primary_key": ["id"],
    "foreign_keys": [{"columns": ["owner_id"], "referred_table": "users", "referred_columns": ["id"]}],
    "row_count": 20,
}
ROW_CHANGE: dict[str, Any] = {
    "table": "notes",
    "op": "update",
    "pk": "N-001",
    "before": {"id": "N-001", "status": "draft"},
    "after": {"id": "N-001", "status": "active"},
    "changed_columns": ["status"],
}

#: model class → one valid payload that sets (almost) every field to a non-default value.
SAMPLES: dict[type[BaseModel], dict[str, Any]] = {
    # episode
    core.EpisodeConfig: EPISODE_CONFIG,
    core.EpisodeStatus: {
        "seed": 3,
        "initial_time": TIME,
        "time_advance_per_step_seconds": 60,
        "step_index": 2,
        "tool_calls": 2,
        "status": "terminated",
        "termination_reason": "final_answer",
        "final_answer": "done",
        "principal": {"user_id": "user_1", "role": "editor"},
        "config": EPISODE_CONFIG,
        "initial_snapshot_hash": HASH_A,
        "final_snapshot_hash": HASH_B,
        "shaping_total": -0.02,
        "per_step_shaping": [0.0, -0.02],
        "gym_id": "faulty",
        "gym_version": "0.1.0",
    },
    core.FinalAnswerAction: {"type": "final_answer", "content": "All done."},
    core.ToolCallAction: {
        "type": "tool_call",
        "tool_name": "get_note",
        "arguments": {"note_id": "N-001"},
        "call_id": "call_1",
        "argument_error": "Expecting value: line 1 column 1",
    },
    core.Observation: OBSERVATION,
    core.SnapshotRef: {"snapshot_hash": HASH_A, "engine": "sqlite", "gym_id": "faulty", "gym_version": "0.1.0", "size_bytes": 4096, "uri": "file:///x"},
    core.StateDiffSummary: DIFF_SUMMARY,
    core.StepInfo: STEP_INFO,
    core.StepResult: {"observation": OBSERVATION, "reward": 0.5, "terminated": True, "truncated": True, "info": STEP_INFO},
    core.TableChangeCounts: TABLE_COUNTS,
    # evaluation
    core.CollateralFinding: EVALUATION_REPORT["collateral_damage"][0],
    core.EvaluationReport: EVALUATION_REPORT,
    core.ValidationCheck: VALIDATION_CHECK,
    core.ValidationReport: VALIDATION_REPORT,
    core.GymValidationReport: {
        "valid": False,
        "gym_id": "faulty",
        "version": "0.1.0",
        "package_hash": HASH_A,
        "checks": [VALIDATION_CHECK],
        "tool_case_results": [{"id": "c1", "tool": "get_note", "passed": True, "problems": [], "duration_ms": 1.0}],
        "task_reports": {"task_1": VALIDATION_REPORT},
        "stats": {"tools": 15, "tables": {"notes": 20}},
        "duration_ms": 99.0,
    },
    # export
    core.ExportMetadata: {
        "seed": 1,
        "difficulty": "easy",
        "category": "housekeeping",
        "termination": "final_answer",
        "benchmark": "smoke",
        "is_scripted": True,
        "format": "anthropic",
        "custom_key": "kept",
    },
    core.ExportRewards: {"terminal": 1.0, "shaped": 0.9, "success": True, "per_step": [0.0, -0.1]},
    core.TrainingExportRecord: {
        "run_id": "run_1",
        "task_id": "task_1",
        "gym": "faulty@0.1.0",
        "model": "scripted/oracle",
        "system": "You are careful.",
        "messages": [{"role": "user", "content": "Archive the agenda."}],
        "tools": [{"name": "get_note", "description": "Fetch one note.", "input_schema": {"type": "object"}}],
        "rewards": {"terminal": 1.0, "shaped": 1.0, "success": True, "per_step": [0.0]},
        "verifier_results": [VERIFIER_RESULT],
        "metadata": {"seed": 1, "difficulty": "easy", "format": "openai"},
    },
    # llm
    core.Capabilities: {"native_tool_calling": True, "parallel_tool_calls": True, "max_context": 1000, "reasoning_summaries": True},
    core.ConnectionStatus: {
        "ok": True,
        "latency_ms": 12.5,
        "message": "fine",
        "resolved_model": "sample-1-2026",
        "native_tool_calling": False,
        "details": {"region": "local"},
    },
    core.Message: MESSAGE,
    core.ModelConfig: MODEL_CONFIG,
    core.ModelPricing: MODEL_CONFIG["pricing"],
    core.ModelResponse: {
        "message": MESSAGE,
        "finish_reason": "tool_calls",
        "usage": USAGE,
        "provider_response_id": "resp_1",
        "resolved_model": "sample-1-2026",
        "latency_ms": 42.0,
        "protocol_error": "could not parse the action block",
    },
    core.SamplingParams: {"temperature": 0.1, "max_output_tokens": 64, "seed": 5, "timeout_seconds": 9.0, "extra": {"top_k": 3}},
    core.ToolCall: TOOL_CALL,
    core.Usage: USAGE,
    # manifest
    core.ActingPrincipal: ACTING_PRINCIPAL,
    core.DatabaseSpec: MANIFEST["database"],
    core.SeedDatabaseSpec: {
        "id": "db_2026_q1",
        "name": "First quarter",
        "description": "Smaller data set.",
        "file": "database/seeds/q1.sql",
        "default": True,
        "initial_time": TIME,
        "acting_principal": ACTING_PRINCIPAL,
        "source": {"database_id": "db_1"},
    },
    core.EnvironmentSpec: MANIFEST["environment"],
    core.GymLimits: MANIFEST["limits"],
    core.GymManifest: MANIFEST,
    core.GymView: {"id": "open_notes", "label": "Open notes", "description": "d", "base_table": "notes", "sql": "SELECT * FROM notes"},
    core.RuntimeSpec: MANIFEST["runtime"],
    # state
    core.ColumnInfo: COLUMN,
    core.ForeignKeyInfo: TABLE_INFO["foreign_keys"][0],
    core.RowChange: ROW_CHANGE,
    core.SchemaInfo: {"engine": "sqlite", "tables": [TABLE_INFO]},
    core.StateDiff: {"changes": [ROW_CHANGE], "summary": DIFF_SUMMARY, "initial_hash": HASH_A, "final_hash": HASH_B, "truncated": True},
    core.TableInfo: TABLE_INFO,
    # task
    core.EpisodeSettings: TASK["episode"],
    core.GymRef: TASK["gym"],
    core.InitialStateRef: {"type": "previous_run_final_state", "run_id": "run_1"},
    core.Limits: LIMITS,
    core.OracleAction: TASK["oracle_solution"][0],
    core.RetryPolicy: TASK["retry_policy"],
    core.RewardConfig: TASK["reward"],
    core.SamplingOverrides: TASK["sampling"],
    core.ShapingConfig: SHAPING,
    core.SuccessCriteria: TASK["success_criteria"],
    core.TaskDefinition: TASK,
    core.ToolPolicy: TOOL_POLICY,
    # tools
    core.ToolDefinition: TOOL_DEFINITION,
    core.ToolErrorPayload: {"code": "NOT_FOUND", "message": "Note 'N-999' was not found.", "details": {"id": "N-999"}},
    core.ToolExample: TOOL_DEFINITION["examples"][0],
    core.ToolMeta: {"page": 2, "page_size": 5, "total": 20, "has_more": True, "truncated": True, "note": "cut", "cursor": "extra-kept"},
    core.ToolResult: {"ok": True, "data": {"notes": []}, "meta": {"page": 1, "page_size": 5, "total": 0, "has_more": False}},
    core.ToolsFile: {"schema_version": "1.0", "definitions": {"Note": {"type": "object"}}, "tools": [TOOL_DEFINITION]},
    core.ToolSpec: {"name": "get_note", "description": "Fetch one note.", "input_schema": {"type": "object"}},
    # trajectory
    core.GymSnapshotInfo: GYM_SNAPSHOT,
    core.ModelConfigSnapshot: MODEL_SNAPSHOT,
    core.RunConfigSnapshot: RUN_CONFIG,
    core.RunOutcome: RUN_OUTCOME,
    core.RunRecord: {"run_id": "run_1", "is_scripted": True, "config": RUN_CONFIG, "steps": [TRAJECTORY_STEP], "outcome": RUN_OUTCOME},
    core.TrajectoryStep: TRAJECTORY_STEP,
    # verifiers
    core.AllowedChange: STATE_DIFF_VERIFIER["allowed_changes"][0],
    core.CompositeVerifier: COMPOSITE_VERIFIER,
    core.ExpectedChange: STATE_DIFF_VERIFIER["expected_changes"][0],
    core.LlmJudgeVerifier: JUDGE_VERIFIER,
    core.PythonVerifier: PYTHON_VERIFIER,
    core.SqlExpect: SQL_VERIFIER["expect"],
    core.SqlVerifier: SQL_VERIFIER,
    core.StateDiffVerifier: STATE_DIFF_VERIFIER,
    core.ToolOutputVerifier: TOOL_OUTPUT_VERIFIER,
    core.VerifierBase: {"id": "v_base", "description": "d", "required": False, "weight": 0.5, "failure_message": "f", "timeout_seconds": 1.0},
    core.VerifierResult: VERIFIER_RESULT,
    # sft
    core.SftToolCall: {"id": "call_1", "name": "get_note", "arguments": {"note_id": "N-001"}},
    core.SftToolResult: {"ok": False, "content": '{"ok":false,"error":{"code":"NOT_FOUND"}}', "error_code": "NOT_FOUND"},
    core.SftTurn: {
        "id": "t_1",
        "role": "assistant",
        "content": "Let me look at the note.",
        "thinking": "The user names a note; I read it before I answer.",
        "thinking_origin": "human",
        "origin": "human",
        "tool_calls": [{"id": "call_1", "name": "get_note", "arguments": {"note_id": "N-001"}}],
        "tags": ["uncertainty_disclosed"],
    },
    core.SftSettings: {
        "gym": TASK["gym"],
        "initial_state": {"type": "seed_database", "seed_id": "default"},
        "episode": TASK["episode"],
        "acting_principal_override": ACTING_PRINCIPAL,
        "system_message": "Answer briefly.",
        "tool_policy": TOOL_POLICY,
    },
}


def exported_models() -> list[type[BaseModel]]:
    """Every pydantic model reachable through ``rlgym_core.__all__``."""
    found = [getattr(core, name) for name in core.__all__]
    return sorted((obj for obj in found if isinstance(obj, type) and issubclass(obj, BaseModel)), key=lambda cls: cls.__name__)


def extra_mode(model: type[BaseModel]) -> str:
    return str(model.model_config.get("extra") or "ignore")
