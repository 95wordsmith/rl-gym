"""Dashboard and analytics (spec §16, §17). Every number is computed from stored runs — nothing is made up.

Runs of the scripted testing provider are excluded unless ``include_scripted`` is set.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import utcnow
from ..models import Batch, Gym, GymVersion, ModelEntry, Run, RunEvent, Task
from ..rollouts import metrics
from ..run_mgmt import service as runs

REWARD_BINS = 10
_TOP_SEQUENCES = 15


def _scripted(include_scripted: bool) -> str:
    return "include" if include_scripted else "exclude"


def _day(value: datetime | None) -> str | None:
    return value.date().isoformat() if value else None


def timeline(records: list[dict[str, Any]], *, days: int, now: datetime | None = None) -> list[dict[str, Any]]:
    """Per-day counts and rates over the last ``days`` days (days without runs are included with zeros)."""
    now = now or utcnow()
    start = (now - timedelta(days=days - 1)).date()
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        day = _day(record.get("finished_at") or record.get("created_at"))
        if day:
            buckets[day].append(record)
    points = []
    for offset in range(days):
        day = (start + timedelta(days=offset)).isoformat()
        group = buckets.get(day, [])
        summary = metrics.summarize(group)
        points.append(
            {
                "date": day,
                "runs": summary["runs"],
                "counted": summary["counted"],
                "succeeded": summary["succeeded"],
                "failed": summary["status_counts"].get("failed", 0),
                "errors": summary["errors"],
                "timeouts": summary["timeouts"],
                "cancelled": summary["cancelled"],
                "success_rate": summary["success_rate"],
                "mean_reward": summary["mean_reward"],
                "mean_duration_ms": summary["mean_duration_ms"],
                "total_cost": summary["total_cost"],
            }
        )
    return points


def reward_distribution(records: list[dict[str, Any]], bins: int = REWARD_BINS) -> list[dict[str, Any]]:
    """Histogram of terminal rewards in ``bins`` equal buckets over [0, 1] (evaluated runs only)."""
    counts = [0] * bins
    for record in records:
        reward = record.get("terminal_reward")
        if reward is None or not metrics.is_counted(record):
            continue
        counts[min(bins - 1, max(0, int(float(reward) * bins)))] += 1
    return [{"from": index / bins, "to": (index + 1) / bins, "count": count} for index, count in enumerate(counts)]


async def _entity_counts(session: AsyncSession) -> dict[str, int]:
    async def count(statement: Any) -> int:
        return int(await session.scalar(statement) or 0)

    return {
        "gyms": await count(select(func.count()).select_from(Gym).where(Gym.active_version.is_not(None))),
        "tools": await count(
            select(func.coalesce(func.sum(GymVersion.tool_count), 0))
            .select_from(GymVersion)
            .join(Gym, (Gym.id == GymVersion.gym_id) & (Gym.active_version == GymVersion.version))
        ),
        "models": await count(select(func.count()).select_from(ModelEntry).where(ModelEntry.is_scripted.is_(False))),
        "tasks": await count(select(func.count()).select_from(Task).where(Task.archived.is_(False))),
        "validated_tasks": await count(select(func.count()).select_from(Task).where(Task.archived.is_(False), Task.validation_status == "validated")),
        "batches": await count(select(func.count()).select_from(Batch)),
    }


async def dashboard(platform: PlatformContext, session: AsyncSession, *, include_scripted: bool = False, days: int = 30) -> dict[str, Any]:
    days = max(1, min(days, 365))
    scripted = _scripted(include_scripted)
    records = await runs.load_records(session, scripted=scripted)
    window_start = utcnow() - timedelta(days=days)
    recent_window = [record for record in records if (record.get("created_at") or window_start) >= window_start]
    totals = await _entity_counts(session)
    totals["runs"] = len(records)
    totals["scripted_runs_hidden"] = 0
    if not include_scripted:
        totals["scripted_runs_hidden"] = int(await session.scalar(select(func.count()).select_from(Run).where(Run.is_scripted.is_(True))) or 0)

    recent_runs = (await runs.list_runs(session, scripted=scripted, page=1, page_size=10)).items
    statement = (
        select(GymVersion, Gym.name)
        .join(Gym, Gym.id == GymVersion.gym_id)
        .order_by(GymVersion.created_at.desc(), GymVersion.id.desc())
        .limit(8)
    )
    registrations = [
        {
            "gym_id": version.gym_id,
            "name": name,
            "version": version.version,
            "status": version.status,
            "trusted": version.trusted,
            "tool_count": version.tool_count,
            "created_at": version.created_at,
        }
        for version, name in (await session.execute(statement)).all()
    ]
    by_model = metrics.breakdown(records, "model_id", label_key="model_display_name")
    for row in by_model:
        sample = next((record for record in records if record["model_id"] == row["model_id"]), {})
        row["model_label"] = sample.get("model_label")
        row["provider"] = sample.get("provider")
        row["is_scripted"] = bool(sample.get("is_scripted"))
    return {
        "include_scripted": include_scripted,
        "days": days,
        "totals": totals,
        "overall": metrics.summarize(records),
        "active_runs": sum(1 for record in records if record["status"] in runs.ACTIVE),
        "recent_runs": [runs.serialize(run) for run in recent_runs],
        "recent_gym_registrations": registrations,
        "by_model": by_model,
        "by_gym": metrics.breakdown(records, "gym_id"),
        "timeline": timeline(recent_window, days=days),
        "reward_distribution": reward_distribution(records),
        "has_data": bool(records),
    }


# --------------------------------------------------------------------------- analytics
async def tool_usage(session: AsyncSession, run_ids: list[str]) -> dict[str, Any]:
    """Tool frequency, per-tool error rate and the most common tool sequences across the given runs."""
    if not run_ids:
        return {"tools": [], "bigrams": [], "trigrams": [], "runs": 0}
    stats: dict[str, dict[str, Any]] = {}
    sequences: dict[str, list[str]] = defaultdict(list)
    for start in range(0, len(run_ids), 500):
        chunk = run_ids[start : start + 500]
        statement = (
            select(RunEvent.run_id, RunEvent.tool_name, RunEvent.type, RunEvent.status, RunEvent.duration_ms)
            .where(RunEvent.run_id.in_(chunk), RunEvent.type.in_(("tool_call", "tool_result")))
            .order_by(RunEvent.run_id, RunEvent.seq)
        )
        for run_id, tool_name, kind, status, duration in (await session.execute(statement)).all():
            if not tool_name:
                continue
            entry = stats.setdefault(tool_name, {"tool_name": tool_name, "calls": 0, "ok": 0, "errors": 0, "runs": set(), "duration_total": 0.0, "timed": 0})
            if kind == "tool_call":
                entry["calls"] += 1
                entry["runs"].add(run_id)
                sequences[run_id].append(tool_name)
            else:
                if status == "ok":
                    entry["ok"] += 1
                else:
                    entry["errors"] += 1
                if duration is not None:
                    entry["duration_total"] += float(duration)
                    entry["timed"] += 1
    tools = []
    for entry in stats.values():
        finished = entry["ok"] + entry["errors"]
        tools.append(
            {
                "tool_name": entry["tool_name"],
                "calls": entry["calls"],
                "runs": len(entry["runs"]),
                "errors": entry["errors"],
                "error_rate": entry["errors"] / finished if finished else None,
                "mean_duration_ms": entry["duration_total"] / entry["timed"] if entry["timed"] else None,
            }
        )
    tools.sort(key=lambda row: (-row["calls"], row["tool_name"]))

    def ngrams(size: int) -> list[dict[str, Any]]:
        counter: Counter[tuple[str, ...]] = Counter()
        seen_in: dict[tuple[str, ...], set[str]] = defaultdict(set)
        for run_id, sequence in sequences.items():
            for index in range(len(sequence) - size + 1):
                gram = tuple(sequence[index : index + size])
                counter[gram] += 1
                seen_in[gram].add(run_id)
        return [{"sequence": list(gram), "count": count, "runs": len(seen_in[gram])} for gram, count in counter.most_common(_TOP_SEQUENCES)]

    return {"tools": tools, "bigrams": ngrams(2), "trigrams": ngrams(3), "runs": len(sequences)}


def model_task_matrix(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Models compared on the same tasks: one row per task, one cell per model."""
    models: dict[str, dict[str, Any]] = {}
    tasks: dict[str, dict[str, Any]] = {}
    cells: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        if not record.get("task_id") or not record.get("model_id"):
            continue
        models.setdefault(
            record["model_id"],
            {"model_id": record["model_id"], "model_display_name": record["model_display_name"], "model_label": record["model_label"], "is_scripted": record["is_scripted"]},
        )
        tasks.setdefault(
            record["task_id"],
            {"task_id": record["task_id"], "task_name": record["task_name"], "gym_id": record["gym_id"], "difficulty": record["difficulty"], "category": record["category"]},
        )
        cells[(record["task_id"], record["model_id"])].append(record)
    rows = []
    for task_id, task in sorted(tasks.items(), key=lambda item: (str(item[1]["gym_id"]), str(item[1]["task_name"]))):
        row_cells = {}
        for model_id in models:
            group = cells.get((task_id, model_id))
            if not group:
                continue
            summary = metrics.summarize(group)
            row_cells[model_id] = {
                "runs": summary["runs"],
                "counted": summary["counted"],
                "succeeded": summary["succeeded"],
                "success_rate": summary["success_rate"],
                "mean_reward": summary["mean_reward"],
                "mean_steps": summary["mean_steps"],
                "mean_duration_ms": summary["mean_duration_ms"],
                "mean_cost": summary["mean_cost"],
            }
        rows.append({**task, "cells": row_cells})
    return {"models": list(models.values()), "tasks": rows}


async def analytics(
    platform: PlatformContext,
    session: AsyncSession,
    *,
    include_scripted: bool = False,
    gym_id: str | None = None,
    model_id: str | None = None,
    task_id: str | None = None,
    benchmark: str | None = None,
    difficulty: str | None = None,
    category: str | None = None,
    batch_id: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> dict[str, Any]:
    filters = {
        "gym_id": gym_id,
        "model_id": model_id,
        "task_id": task_id,
        "benchmark": benchmark,
        "difficulty": difficulty,
        "category": category,
        "batch_id": batch_id,
        "since": since,
        "until": until,
    }
    records = await runs.load_records(session, with_verifiers=True, scripted=_scripted(include_scripted), **filters)
    counted_ids = [record["id"] for record in records if metrics.is_counted(record)]
    by_model = metrics.breakdown(records, "model_id", label_key="model_display_name", with_consistency=True)
    for row in by_model:
        sample = next((record for record in records if record["model_id"] == row["model_id"]), {})
        row["model_label"] = sample.get("model_label")
        row["provider"] = sample.get("provider")
        row["is_scripted"] = bool(sample.get("is_scripted"))
    model_gym = []
    for (model, gym), group in metrics.group_by(records, lambda record: (record["model_id"], record["gym_id"])).items():
        model_gym.append({"model_id": model, "model_display_name": group[0]["model_display_name"], "gym_id": gym, **metrics.summarize(group)})
    model_gym.sort(key=lambda row: (str(row["model_display_name"]), str(row["gym_id"])))
    return {
        "include_scripted": include_scripted,
        "filters": {key: value for key, value in filters.items() if value is not None},
        "has_data": bool(records),
        "truncated": len(records) >= runs.MAX_RECORDS,
        "overall": metrics.summarize(records),
        "consistency": metrics.consistency(records),
        "by_model": by_model,
        "by_gym": metrics.breakdown(records, "gym_id"),
        "by_model_and_gym": model_gym,
        "by_difficulty": metrics.breakdown(records, "difficulty"),
        "by_category": metrics.breakdown(records, "category"),
        "by_task": metrics.breakdown(records, "task_id", label_key="task_name", with_consistency=True),
        "model_task_matrix": model_task_matrix(records),
        "tool_usage": await tool_usage(session, counted_ids),
        "verifier_failures": metrics.verifier_failures(records),
        "reward_distribution": reward_distribution(records),
        "definitions": metrics.__doc__,
    }


EXPORT_SECTIONS = ("by_model", "by_gym", "by_model_and_gym", "by_difficulty", "by_category", "by_task", "verifier_failures", "tools", "runs")


async def export_section(platform: PlatformContext, session: AsyncSession, section: str, **filters: Any) -> list[dict[str, Any]]:
    """Rows of one analytics table for CSV / JSON export."""
    from ..errors import Invalid
    from ..export import results as result_export

    if section not in EXPORT_SECTIONS:
        raise Invalid(f"section must be one of {', '.join(EXPORT_SECTIONS)}", details={"field": "section"})
    include_scripted = bool(filters.pop("include_scripted", False))
    if section == "runs":
        records = await runs.load_records(session, with_verifiers=True, scripted=_scripted(include_scripted), **filters)
        return [result_export.run_row(record) for record in records]
    data = await analytics(platform, session, include_scripted=include_scripted, **filters)
    rows = data["tool_usage"]["tools"] if section == "tools" else data[section]
    return result_export.flatten_metrics(rows)
