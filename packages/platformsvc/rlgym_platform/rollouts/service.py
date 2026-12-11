"""Batch runs and benchmarks (spec §11): a task or a set of tasks × N repeats × M models as one tracked job."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import utcnow
from ..errors import Conflict, Invalid, NotFound
from ..events import batch_channel, run_channel
from ..model_mgmt import service as models
from ..models import Batch, Run, Task, User
from ..paging import Page, paginate
from ..run_mgmt import service as runs
from ..task_mgmt import service as tasks
from . import metrics

MAX_BATCH_RUNS = 2000
MAX_REPEATS = 50
ACTIVE = ("queued", "running")
SEED_MODES = ("increment", "fixed")


async def get_batch(session: AsyncSession, batch_id: str) -> Batch:
    batch = await session.get(Batch, batch_id)
    if batch is None:
        raise NotFound(f"Batch {batch_id!r} was not found.")
    return batch


async def list_benchmarks(platform: PlatformContext, session: AsyncSession) -> list[dict[str, Any]]:
    """Benchmarks are named sets of tasks (a task's ``benchmark`` field)."""
    rows = (await session.scalars(select(Task).where(Task.archived.is_(False), Task.benchmark.is_not(None)).order_by(Task.benchmark, Task.id))).all()
    grouped: dict[str, dict[str, Any]] = {}
    for row in rows:
        entry = grouped.setdefault(row.benchmark, {"name": row.benchmark, "task_ids": [], "validated": 0, "gyms": set(), "difficulties": {}})
        entry["task_ids"].append(row.id)
        entry["gyms"].add(row.gym_id)
        entry["difficulties"][row.difficulty] = entry["difficulties"].get(row.difficulty, 0) + 1
        if tasks.effective_validation(platform, row)[0] == "validated":
            entry["validated"] += 1
    return [{**entry, "gyms": sorted(entry["gyms"]), "tasks": len(entry["task_ids"])} for entry in grouped.values()]


async def create_batch(
    platform: PlatformContext,
    session: AsyncSession,
    actor: User | None,
    *,
    name: str = "",
    task_ids: list[str] | None = None,
    benchmark: str | None = None,
    model_ids: list[str],
    repeats: int = 1,
    concurrency: int | None = None,
    seed_mode: str = "increment",
    allow_unvalidated: bool = False,
) -> Batch:
    """Create the batch and all of its runs (queued, each with its own frozen config).

    The caller enqueues ``execute_batch`` after the transaction has committed.
    """
    if seed_mode not in SEED_MODES:
        raise Invalid(f"seed_mode must be one of {', '.join(SEED_MODES)}", details={"field": "seed_mode"})
    if not 1 <= repeats <= MAX_REPEATS:
        raise Invalid(f"repeats must be between 1 and {MAX_REPEATS}.", details={"field": "repeats"})
    model_ids = list(dict.fromkeys(model_ids or []))
    if not model_ids:
        raise Invalid("Select at least one model.", details={"field": "model_ids"})
    if benchmark:
        statement = select(Task).where(Task.benchmark == benchmark, Task.archived.is_(False)).order_by(Task.id)
        task_rows = list((await session.scalars(statement)).all())
        if not task_rows:
            raise Invalid(f"Benchmark {benchmark!r} has no tasks.", details={"field": "benchmark"})
    else:
        task_rows = [await tasks.get_task(session, task_id) for task_id in dict.fromkeys(task_ids or [])]
        if not task_rows:
            raise Invalid("Select at least one task or a benchmark.", details={"field": "task_ids"})

    unvalidated = [row.id for row in task_rows if tasks.effective_validation(platform, row)[0] != "validated"]
    if unvalidated and (benchmark or not allow_unvalidated):
        raise Conflict(
            f"{len(unvalidated)} task(s) have not passed oracle validation. "
            + ("Benchmarks only run validated tasks." if benchmark else "Validate them first, or explicitly allow unvalidated tasks for this batch."),
            details={"task_ids": unvalidated[:50]},
        )
    entries = [await models.get_model(session, model_id) for model_id in model_ids]
    disabled = [entry.display_name for entry in entries if not entry.enabled]
    if disabled:
        raise Conflict(f"Disabled model(s): {', '.join(disabled)}.")
    total = len(task_rows) * len(entries) * repeats
    if total > MAX_BATCH_RUNS:
        raise Invalid(f"This batch would create {total} runs; the limit is {MAX_BATCH_RUNS}.")
    limit = platform.settings.max_batch_concurrency
    concurrency = max(1, min(int(concurrency or platform.settings.worker_concurrency), limit))

    batch = Batch(
        name=name.strip()[:200] or (f"{benchmark} benchmark" if benchmark else f"{len(task_rows)} task(s) × {len(entries)} model(s) × {repeats}"),
        status="queued",
        total_runs=total,
        completed_runs=0,
        includes_scripted=any(entry.is_scripted for entry in entries),
        created_by=actor.id if actor else None,
        config={
            "task_ids": [row.id for row in task_rows],
            "model_ids": model_ids,
            "benchmark": benchmark,
            "repeats": repeats,
            "concurrency": concurrency,
            "seed_mode": seed_mode,
            "unvalidated_task_ids": unvalidated,
        },
    )
    session.add(batch)
    await session.flush()
    for task_row in task_rows:
        base_seed = int((task_row.definition.get("episode") or {}).get("seed") or 0)
        for entry in entries:
            for repeat in range(repeats):
                await runs.create_run(
                    platform,
                    session,
                    actor,
                    task_id=task_row.id,
                    model_id=entry.id,
                    seed=base_seed + repeat if seed_mode == "increment" else base_seed,
                    batch_id=batch.id,
                    repeat_index=repeat,
                )
    return batch


async def list_batches(session: AsyncSession, *, status: str | None = None, page: int | None = None, page_size: int | None = None) -> Page[Batch]:
    statement = select(Batch)
    if status == "active":
        statement = statement.where(Batch.status.in_(ACTIVE))
    elif status:
        statement = statement.where(Batch.status == status)
    return await paginate(session, statement.order_by(Batch.id.desc()), page, page_size)


async def status_counts(session: AsyncSession, batch_ids: list[str]) -> dict[str, dict[str, int]]:
    if not batch_ids:
        return {}
    statement = select(Run.batch_id, Run.status, func.count()).where(Run.batch_id.in_(batch_ids)).group_by(Run.batch_id, Run.status)
    counts: dict[str, dict[str, int]] = {}
    for batch_id, status, count in (await session.execute(statement)).all():
        counts.setdefault(batch_id, {})[status] = int(count)
    return counts


def serialize(batch: Batch, counts: dict[str, int] | None = None) -> dict[str, Any]:
    counts = counts or {}
    finished = sum(count for status, count in counts.items() if status in runs.TERMINAL) if counts else batch.completed_runs
    return {
        "id": batch.id,
        "name": batch.name,
        "status": batch.status,
        "control": batch.control,
        "config": batch.config,
        "total_runs": batch.total_runs,
        "completed_runs": finished,
        "progress": (finished / batch.total_runs) if batch.total_runs else 0.0,
        "status_counts": counts,
        "includes_scripted": batch.includes_scripted,
        "error": batch.error,
        "created_at": batch.created_at,
        "started_at": batch.started_at,
        "finished_at": batch.finished_at,
    }


async def cancel_batch(platform: PlatformContext, session: AsyncSession, batch_id: str) -> tuple[Batch, list[str]]:
    """Cancel the batch: queued runs are cancelled immediately, running runs are told to cancel.

    Finished runs keep their results (partial results stay available). Returns the batch and the ids of
    the runs whose listeners should be notified.
    """
    batch = await get_batch(session, batch_id)
    if batch.status not in ACTIVE:
        raise Conflict(f"The batch has already finished ({batch.status}).")
    batch.control = "cancel"
    now = utcnow()
    touched: list[str] = []
    for run in (await session.scalars(select(Run).where(Run.batch_id == batch_id, Run.status.in_(runs.ACTIVE)))).all():
        if run.status == "queued":
            run.status = "cancelled"
            run.termination_reason = "cancelled"
            run.finished_at = now
        run.control = "cancel"
        touched.append(run.id)
    await session.flush()
    await runs.refresh_batch_progress(session, batch_id)
    return batch, touched


async def notify(platform: PlatformContext, batch_id: str, run_ids: list[str] | None = None) -> None:
    await platform.bus.publish(batch_channel(batch_id), {"batch_id": batch_id})
    for run_id in run_ids or []:
        await platform.bus.publish(run_channel(run_id), {"run_id": run_id})


async def results(platform: PlatformContext, session: AsyncSession, batch_id: str) -> dict[str, Any]:
    """Metrics of a batch from the runs finished so far (valid while the batch is still running)."""
    batch = await get_batch(session, batch_id)
    records = await runs.load_records(session, with_verifiers=True, batch_id=batch_id)
    counts = (await status_counts(session, [batch_id])).get(batch_id, {})
    by_model = metrics.breakdown(records, "model_id", label_key="model_display_name", with_consistency=True)
    for row in by_model:
        sample = next((record for record in records if record["model_id"] == row["model_id"]), {})
        row["model_label"] = sample.get("model_label")
        row["is_scripted"] = bool(sample.get("is_scripted"))
    matrix = []
    for (task_id, model_id), group in metrics.group_by(records, lambda record: (record["task_id"], record["model_id"])).items():
        summary = metrics.summarize(group)
        n, c = summary["counted"], summary["succeeded"]
        matrix.append(
            {
                "task_id": task_id,
                "task_name": group[0]["task_name"],
                "difficulty": group[0]["difficulty"],
                "model_id": model_id,
                "model_display_name": group[0]["model_display_name"],
                "runs": summary["runs"],
                "counted": n,
                "succeeded": c,
                "success_rate": summary["success_rate"],
                "mean_reward": summary["mean_reward"],
                "all_passed": bool(n) and c == n,
                "any_passed": c > 0,
                "mean_steps": summary["mean_steps"],
                "mean_duration_ms": summary["mean_duration_ms"],
                "run_ids": [record["id"] for record in sorted(group, key=lambda record: record["repeat_index"])],
                "outcomes": [record["success"] if metrics.is_counted(record) else None for record in sorted(group, key=lambda record: record["repeat_index"])],
            }
        )
    matrix.sort(key=lambda row: (str(row["task_name"]), str(row["model_display_name"])))
    return {
        "batch": serialize(batch, counts),
        "partial": batch.status in ACTIVE,
        "overall": metrics.summarize(records),
        "consistency": metrics.consistency(records),
        "by_model": by_model,
        "by_task": metrics.breakdown(records, "task_id", label_key="task_name"),
        "by_difficulty": metrics.breakdown(records, "difficulty"),
        "matrix": matrix,
        "verifier_failures": metrics.verifier_failures(records),
        "definitions": metrics.__doc__,
    }
