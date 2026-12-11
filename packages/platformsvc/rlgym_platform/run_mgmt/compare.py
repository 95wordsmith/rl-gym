"""Side-by-side comparison of 2–4 runs (spec §15): config diff, trajectory alignment by step, verifier
result diff and final-state diff."""

from __future__ import annotations

import asyncio
from typing import Any

from rlgym_envruntime import compute_diff
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..errors import Invalid
from ..models import Run, RunEvent
from .service import get_run, serialize

_TEXT_LIMIT = 1200
#: Config paths that always differ between runs and carry no information.
_IGNORED_PATHS = ("frozen_at", "refrozen_from")


def _flatten(value: Any, prefix: str = "") -> dict[str, Any]:
    """``{"a": {"b": 1}}`` → ``{"a.b": 1}``. Lists are compared as whole values."""
    if isinstance(value, dict) and value:
        flat: dict[str, Any] = {}
        for key, item in value.items():
            flat.update(_flatten(item, f"{prefix}.{key}" if prefix else str(key)))
        return flat
    return {prefix: value}


def config_diff(configs: list[dict[str, Any]]) -> dict[str, Any]:
    flats = [_flatten({key: value for key, value in config.items() if key not in _IGNORED_PATHS}) for config in configs]
    paths = sorted({path for flat in flats for path in flat})
    different, same = [], 0
    for path in paths:
        values = [flat.get(path) for flat in flats]
        if all(value == values[0] for value in values[1:]):
            same += 1
        else:
            different.append({"path": path, "values": values})
    return {"different": different, "identical_fields": same}


def _clip(text: str | None) -> str | None:
    if text is None or len(text) <= _TEXT_LIMIT:
        return text
    return text[:_TEXT_LIMIT] + f"… (+{len(text) - _TEXT_LIMIT} chars)"


def align_steps(events_by_run: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """One row per step number; each cell holds what that run did in that step."""
    per_run: list[dict[int, dict[str, Any]]] = []
    for events in events_by_run:
        steps: dict[int, dict[str, Any]] = {}
        for event in events:
            kind = event.get("type")
            if kind not in ("agent_message", "tool_call", "tool_result", "error"):
                continue
            cell = steps.setdefault(int(event.get("step") or 0), {"content": None, "reasoning_summary": None, "tool_calls": [], "errors": []})
            if kind == "agent_message":
                cell["content"] = _clip(event.get("content"))
                cell["reasoning_summary"] = _clip(event.get("reasoning_summary"))
                cell["tokens_in"], cell["tokens_out"] = event.get("tokens_in"), event.get("tokens_out")
            elif kind == "tool_call":
                cell["tool_calls"].append(
                    {"id": event.get("tool_call_id"), "tool_name": event.get("tool_name"), "arguments": event.get("arguments"), "status": None, "error_code": None}
                )
            elif kind == "tool_result":
                call = next((c for c in cell["tool_calls"] if c["id"] == event.get("tool_call_id") and c["status"] is None), None)
                if call is not None:
                    call["status"] = event.get("status")
                    call["error_code"] = (event.get("data") or {}).get("error_code")
                    call["duration_ms"] = event.get("duration_ms")
            else:
                cell["errors"].append({"status": event.get("status"), "content": _clip(event.get("content"))})
        per_run.append(steps)
    numbers = sorted({number for steps in per_run for number in steps})
    rows = []
    for number in numbers:
        cells = [steps.get(number) for steps in per_run]
        signatures = [
            tuple((call["tool_name"], _signature(call["arguments"])) for call in cell["tool_calls"]) if cell else None for cell in cells
        ]
        rows.append({"step": number, "runs": cells, "same_actions": all(signature == signatures[0] for signature in signatures[1:])})
    return rows


def _signature(arguments: Any) -> str:
    import json

    return json.dumps(arguments, sort_keys=True, default=str)


def verifier_diff(evaluations: list[dict[str, Any] | None]) -> list[dict[str, Any]]:
    order: list[str] = []
    info: dict[str, dict[str, Any]] = {}
    for evaluation in evaluations:
        for result in (evaluation or {}).get("verifier_results", []):
            if result["id"] not in info:
                order.append(result["id"])
                info[result["id"]] = {"id": result["id"], "type": result.get("type"), "description": result.get("description"), "required": result.get("required")}
    rows = []
    for verifier_id in order:
        cells = []
        for evaluation in evaluations:
            result = next((r for r in (evaluation or {}).get("verifier_results", []) if r["id"] == verifier_id), None)
            cells.append(
                None
                if result is None
                else {
                    "passed": result.get("passed"),
                    "score": result.get("score"),
                    "explanation": result.get("explanation"),
                    "error": result.get("error"),
                    "expected": result.get("expected"),
                    "actual": result.get("actual"),
                }
            )
        outcomes = {cell["passed"] if cell else None for cell in cells}
        rows.append({**info[verifier_id], "runs": cells, "differs": len(outcomes) > 1})
    return rows


def _final_state_diff(platform: PlatformContext, runs: list[Run], max_rows: int) -> dict[str, Any]:
    """Each run's own change summary, plus row-level diffs of every other run's final state against the first."""
    store = platform.envs.store
    summaries = [(run.outcome or {}).get("state_diff_summary") for run in runs]
    base = runs[0]
    pairs: list[dict[str, Any]] = []
    for other in runs[1:]:
        entry: dict[str, Any] = {"a": base.id, "b": other.id, "available": False, "reason": None}
        if base.gym_id != other.gym_id:
            entry["reason"] = "The runs used different gyms."
        elif not base.final_state_hash or not other.final_state_hash:
            entry["reason"] = "At least one run has no final-state snapshot."
        elif not store.exists(base.final_state_hash) or not store.exists(other.final_state_hash):
            entry["reason"] = "A final-state snapshot is no longer stored."
        elif base.final_state_hash == other.final_state_hash:
            entry.update(available=True, identical=True, diff={"changes": [], "summary": {"tables": {}, "total_changes": 0}, "truncated": False})
        else:
            left = store.open(base.final_state_hash)
            try:
                right = store.open(other.final_state_hash)
                try:
                    diff = compute_diff(left.db, right.db, max_rows=max_rows)
                finally:
                    right.close()
            finally:
                left.close()
            entry.update(available=True, identical=False, diff=diff.model_dump(mode="json"))
        pairs.append(entry)
    same_initial = all(run.initial_state_hash == base.initial_state_hash for run in runs[1:])
    return {"per_run": summaries, "against_first": pairs, "same_initial_state": same_initial}


async def compare_runs(platform: PlatformContext, session: AsyncSession, run_ids: list[str], *, max_rows: int = 200) -> dict[str, Any]:
    run_ids = list(dict.fromkeys(run_ids))
    if not 2 <= len(run_ids) <= 4:
        raise Invalid("Select between 2 and 4 different runs to compare.", details={"field": "run_ids"})
    runs = [await get_run(session, run_id) for run_id in run_ids]
    events_by_run = []
    for run in runs:
        statement = select(RunEvent.payload).where(RunEvent.run_id == run.id).order_by(RunEvent.seq)
        events_by_run.append([dict(payload) for payload in (await session.scalars(statement)).all()])
    final_state = await asyncio.to_thread(_final_state_diff, platform, runs, max_rows)
    return {
        "runs": [serialize(run) for run in runs],
        "config_diff": config_diff([dict(run.config_snapshot or {}) for run in runs]),
        "steps": align_steps(events_by_run),
        "verifiers": verifier_diff([run.evaluation for run in runs]),
        "final_state": final_state,
    }
