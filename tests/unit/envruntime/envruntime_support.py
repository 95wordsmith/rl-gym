"""Helpers shared by the environment-runtime tests (imported by plain module name; see conftest.py)."""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

from rlgym_envruntime import Environment, GymPackage, state_hash

REPO_ROOT = Path(__file__).resolve().parents[3]
HELPDESK_DIR = REPO_ROOT / "packages" / "gyms" / "helpdesk"
FAULTY_DIR = REPO_ROOT / "tests" / "fixtures" / "gyms" / "faulty"

FAULTY_TOOLS = [
    "list_notes",
    "get_note",
    "create_note",
    "update_note",
    "delete_note",
    "crash",
    "bad_output",
    "huge_output",
    "partial_write_then_fail",
    "uses_rng_and_ids",
    "non_dict_return",
    "slow_query",
    "read_only_violation",
    "bad_error_code",
    "odd_return",
]
FAULTY_READ_ONLY = ["list_notes", "get_note", "bad_output", "huge_output", "non_dict_return", "slow_query", "read_only_violation", "bad_error_code"]


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def copy_gym(source: Path, dest: Path, *, edit_manifest: Callable[[dict[str, Any]], None] | None = None) -> Path:
    """Copy a gym package into ``dest`` (optionally doctoring its manifest) and return the new root."""
    shutil.copytree(source, dest, ignore=shutil.ignore_patterns("__pycache__"))
    if edit_manifest is not None:
        manifest = read_json(dest / "gym.json")
        edit_manifest(manifest)
        write_json(dest / "gym.json", manifest)
    return dest


def load(directory: Path) -> GymPackage:
    return GymPackage.load(directory, trusted=True)


def call(env: Environment, tool: str, **arguments: Any):
    """One tool-call step; returns the ``StepResult``."""
    return env.step({"type": "tool_call", "tool_name": tool, "arguments": arguments})


def data_of(result) -> Any:
    wire = result.observation.data
    assert wire["ok"] is True, wire
    return wire["data"]


def error_of(result) -> dict[str, Any]:
    wire = result.observation.data
    assert wire["ok"] is False, wire
    return wire["error"]


def current_hash(env: Environment) -> str:
    return state_hash(env.db)


def note_titles(env: Environment) -> list[str]:
    return [row["title"] for row in env.db.query("SELECT title FROM notes ORDER BY id")]


def run_actions(env: Environment, actions: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    """Step through ``actions`` and return the wire results."""
    return [env.step({"type": "tool_call", "tool_name": tool, "arguments": arguments}).observation.data for tool, arguments in actions]
