"""Benchmark metrics (spec §11). Pure functions over plain run records, so they are easy to test.

Definitions
-----------
* A run is *counted* once it reached a terminal status other than ``cancelled`` (a cancelled run was
  aborted by a person and never evaluated, so it says nothing about the agent).
* ``success_rate`` = succeeded / counted. Runs that ended in ``error`` or ``timed_out`` count as not
  successful; their share is reported separately as ``error_rate`` / ``timeout_rate``.
* Reward statistics use only runs that were actually evaluated (``terminal_reward`` is not null).
* ``pass@k`` — probability that at least one of ``k`` attempts on a task succeeds. With ``n`` counted runs
  of which ``c`` succeeded it is estimated without bias as ``1 - C(n-c, k) / C(n, k)``.
* ``pass^k`` — probability that all ``k`` attempts succeed (consistency): ``C(c, k) / C(n, k)``.
  Both are computed per (task, model) and averaged over the tasks that have at least ``k`` counted runs.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable
from math import comb
from statistics import median
from typing import Any

TERMINAL = ("succeeded", "failed", "error", "cancelled", "timed_out")
MAX_K = 10

Record = dict[str, Any]


def is_counted(record: Record) -> bool:
    return record.get("status") in TERMINAL and record.get("status") != "cancelled"


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _rate(part: int, whole: int) -> float | None:
    return part / whole if whole else None


def _numbers(records: Iterable[Record], key: str) -> list[float]:
    return [float(record[key]) for record in records if record.get(key) is not None]


def pass_at_k(n: int, c: int, k: int) -> float | None:
    """P(at least one success in k of the n runs), ``None`` when there are fewer than k runs."""
    if k < 1 or n < k:
        return None
    return 1.0 - comb(n - c, k) / comb(n, k)


def pass_hat_k(n: int, c: int, k: int) -> float | None:
    """P(all k of the n runs succeed) — pass^k."""
    if k < 1 or n < k:
        return None
    return comb(c, k) / comb(n, k)


def summarize(records: Iterable[Record]) -> dict[str, Any]:
    """Aggregate metrics of one group of runs."""
    records = list(records)
    counted = [record for record in records if is_counted(record)]
    statuses: dict[str, int] = defaultdict(int)
    for record in records:
        statuses[str(record.get("status"))] += 1
    succeeded = sum(1 for record in counted if record.get("success") is True)
    rewards = _numbers(counted, "terminal_reward")
    shaped = _numbers(counted, "shaped_reward")
    tokens = [float((record.get("tokens_in") or 0) + (record.get("tokens_out") or 0)) for record in counted]
    costs = _numbers(counted, "estimated_cost")
    return {
        "runs": len(records),
        "counted": len(counted),
        "active": sum(1 for record in records if record.get("status") not in TERMINAL),
        "status_counts": dict(statuses),
        "succeeded": succeeded,
        "not_successful": len(counted) - succeeded,
        "errors": statuses.get("error", 0),
        "timeouts": statuses.get("timed_out", 0),
        "cancelled": statuses.get("cancelled", 0),
        "success_rate": _rate(succeeded, len(counted)),
        "error_rate": _rate(statuses.get("error", 0), len(counted)),
        "timeout_rate": _rate(statuses.get("timed_out", 0), len(counted)),
        "evaluated": len(rewards),
        "mean_reward": _mean(rewards),
        "median_reward": median(rewards) if rewards else None,
        "mean_shaped_reward": _mean(shaped),
        "mean_steps": _mean(_numbers(counted, "steps")),
        "mean_tool_calls": _mean(_numbers(counted, "tool_calls")),
        "mean_tokens": _mean(tokens),
        "mean_tokens_in": _mean(_numbers(counted, "tokens_in")),
        "mean_tokens_out": _mean(_numbers(counted, "tokens_out")),
        "mean_cost": _mean(costs),
        "total_cost": sum(costs) if costs else 0.0,
        "mean_duration_ms": _mean(_numbers(counted, "duration_ms")),
        "median_duration_ms": median(_numbers(counted, "duration_ms")) if _numbers(counted, "duration_ms") else None,
    }


def consistency(records: Iterable[Record], *, max_k: int = MAX_K) -> dict[str, Any]:
    """pass@k and pass^k for k = 1 … (largest number of repeats of any task), per the module docstring."""
    per_task: dict[tuple[Any, Any], list[bool]] = defaultdict(list)
    for record in records:
        if is_counted(record):
            per_task[(record.get("task_id") or record.get("task_name"), record.get("model_id") or record.get("model_label"))].append(
                record.get("success") is True
            )
    if not per_task:
        return {"max_k": 0, "tasks": 0, "pass_at_k": [], "pass_hat_k": []}
    top = min(max_k, max(len(outcomes) for outcomes in per_task.values()))
    at, hat = [], []
    for k in range(1, top + 1):
        eligible = [(len(outcomes), sum(outcomes)) for outcomes in per_task.values() if len(outcomes) >= k]
        at.append({"k": k, "value": _mean([pass_at_k(n, c, k) or 0.0 for n, c in eligible]), "tasks": len(eligible)})
        hat.append({"k": k, "value": _mean([pass_hat_k(n, c, k) or 0.0 for n, c in eligible]), "tasks": len(eligible)})
    return {"max_k": top, "tasks": len(per_task), "pass_at_k": at, "pass_hat_k": hat}


def verifier_failures(records: Iterable[Record]) -> list[dict[str, Any]]:
    """How often each verifier failed, over the runs in which it was evaluated (most-failed first)."""
    stats: dict[str, dict[str, Any]] = {}
    for record in records:
        if not is_counted(record):
            continue
        for result in record.get("verifier_results") or []:
            key = f"{record.get('task_id') or ''}::{result.get('id')}"
            entry = stats.setdefault(
                key,
                {
                    "verifier_id": result.get("id"),
                    "task_id": record.get("task_id"),
                    "task_name": record.get("task_name"),
                    "type": result.get("type"),
                    "description": result.get("description"),
                    "required": result.get("required"),
                    "evaluated": 0,
                    "failed": 0,
                    "errors": 0,
                },
            )
            entry["evaluated"] += 1
            if result.get("error"):
                entry["errors"] += 1
            if not result.get("passed"):
                entry["failed"] += 1
    rows = [{**entry, "failure_rate": _rate(entry["failed"], entry["evaluated"])} for entry in stats.values()]
    rows.sort(key=lambda row: (-(row["failure_rate"] or 0.0), -row["failed"], str(row["verifier_id"])))
    return rows


def group_by(records: Iterable[Record], key: Callable[[Record], Any]) -> dict[Any, list[Record]]:
    groups: dict[Any, list[Record]] = defaultdict(list)
    for record in records:
        groups[key(record)].append(record)
    return dict(groups)


def breakdown(records: Iterable[Record], key: str, *, label_key: str | None = None, with_consistency: bool = False) -> list[dict[str, Any]]:
    """Metrics per distinct value of ``key`` (rows without a value are grouped under ``None``)."""
    rows = []
    for value, group in group_by(records, lambda record: record.get(key)).items():
        row = {key: value, **summarize(group)}
        if label_key:
            row[label_key] = next((record.get(label_key) for record in group if record.get(label_key)), None)
        if with_consistency:
            row["consistency"] = consistency(group)
        rows.append(row)
    rows.sort(key=lambda row: (-(row["counted"]), str(row.get(key))))
    return rows
