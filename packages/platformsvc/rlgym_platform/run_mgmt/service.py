"""Runs: frozen configuration, listing, control, event replay and live streaming."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

from rlgym_core import TERMINAL_RUN_STATUSES, TaskDefinition, content_hash, iter_verifiers
from rlgym_core.trajectory import GymSnapshotInfo, ModelConfigSnapshot, RunConfigSnapshot
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import utcnow
from ..errors import Conflict, Invalid, NotFound
from ..events import run_channel
from ..gym_mgmt.service import resolve_package
from ..model_mgmt import service as models
from ..models import Batch, ModelEntry, Run, RunEvent, Task, User
from ..paging import Page, paginate
from ..task_mgmt import service as tasks

TERMINAL = frozenset(status.value for status in TERMINAL_RUN_STATUSES)
ACTIVE = ("queued", "running", "paused")
CONTROL_ACTIONS = ("pause", "resume", "stop", "cancel")
SORTS = {
    "created": Run.id.desc(),
    "oldest": Run.id.asc(),
    "reward": Run.terminal_reward.desc().nulls_last(),
    "duration": Run.duration_ms.desc().nulls_last(),
    "cost": Run.estimated_cost.desc(),
}


async def get_run(session: AsyncSession, run_id: str) -> Run:
    run = await session.get(Run, run_id)
    if run is None:
        raise NotFound(f"Run {run_id!r} was not found.")
    return run


# --------------------------------------------------------------------------- creation
async def freeze_config(
    platform: PlatformContext, session: AsyncSession, task_row: Task, entry: ModelEntry, *, seed: int | None = None
) -> tuple[dict[str, Any], TaskDefinition]:
    """Build the frozen configuration of a run (spec §4.6) from the task and model as they are now."""
    definition, package = await tasks.pin_definition(platform, session, tasks.definition_of(task_row))
    original_initial_state = definition.initial_state.model_dump(mode="json", exclude_none=True)
    resolved, _ = await tasks.resolve_initial_state(platform, session, definition.initial_state, package)
    definition.initial_state = resolved
    if seed is not None:
        definition.episode.seed = seed
    status, _ = tasks.effective_validation(platform, task_row)
    definition.validation_status = status  # type: ignore[assignment]
    if entry.is_scripted and not definition.oracle_solution:
        raise Invalid("The scripted testing provider replays a task's oracle solution, and this task has none.")
    snapshot = RunConfigSnapshot(
        task=definition.model_dump(mode="json"),
        model=models.to_snapshot(entry, endpoint=models.default_endpoint(platform, entry.provider)),
        gym=GymSnapshotInfo(id=package.id, version=package.version, manifest_hash=package.manifest_hash, package_hash=package.package_hash),
        system_message_assembled="",
        user_prompt=definition.user_prompt,
        verifier_hashes={verifier.id: content_hash(verifier.model_dump(mode="json")) for verifier in iter_verifiers(definition.verifiers)},
        seed=definition.episode.seed,
        frozen_at=utcnow(),
    )
    config = snapshot.model_dump(mode="json")
    config["initial_state_ref"] = original_initial_state
    return config, definition


def _new_run(
    config: dict[str, Any], definition: dict[str, Any], model: ModelConfigSnapshot, *, task_id: str | None, actor: User | None, **extra: Any
) -> Run:
    gym = config["gym"]
    return Run(
        task_id=task_id,
        task_name=definition.get("name", ""),
        gym_id=gym["id"],
        gym_version=gym["version"],
        model_id=model.model_ref,
        model_label=f"{model.provider}/{model.model_id}",
        model_display_name=model.display_name,
        provider=model.provider,
        is_scripted=model.is_scripted,
        status="queued",
        seed=int(config.get("seed") or 0),
        difficulty=definition.get("difficulty"),
        category=definition.get("category"),
        benchmark=definition.get("benchmark"),
        config_snapshot=config,
        created_by=actor.id if actor else None,
        **extra,
    )


async def create_run(
    platform: PlatformContext,
    session: AsyncSession,
    actor: User | None,
    *,
    task_id: str,
    model_id: str,
    seed: int | None = None,
    batch_id: str | None = None,
    repeat_index: int = 0,
    rerun_of: str | None = None,
) -> Run:
    """Create a queued run with a frozen config. The caller enqueues ``execute_run`` after committing."""
    task_row = await tasks.get_task(session, task_id)
    if task_row.archived:
        raise Conflict("This task is archived.")
    entry = await models.get_model(session, model_id)
    if not entry.enabled:
        raise Conflict(f"Model {entry.display_name!r} is disabled.")
    config, definition = await freeze_config(platform, session, task_row, entry, seed=seed)
    run = _new_run(
        config,
        definition.model_dump(mode="json"),
        ModelConfigSnapshot.model_validate(config["model"]),
        task_id=task_row.id,
        actor=actor,
        batch_id=batch_id,
        repeat_index=repeat_index,
        rerun_of=rerun_of,
    )
    session.add(run)
    await session.flush()
    return run


async def rerun(platform: PlatformContext, session: AsyncSession, actor: User | None, run_id: str, *, mode: str = "frozen") -> Run:
    """Re-run with the exact frozen config, or with the task's and model's current config (spec §15)."""
    source = await get_run(session, run_id)
    if mode == "current":
        if not source.task_id or await session.get(Task, source.task_id) is None:
            raise Conflict("The task of this run no longer exists; only an exact (frozen) re-run is possible.")
        if not source.model_id or await session.get(ModelEntry, source.model_id) is None:
            raise Conflict("The model of this run no longer exists.")
        return await create_run(platform, session, actor, task_id=source.task_id, model_id=source.model_id, rerun_of=source.id)
    if mode != "frozen":
        raise Invalid("mode must be 'frozen' or 'current'.", details={"field": "mode"})

    frozen = RunConfigSnapshot.model_validate(source.config_snapshot)
    package = resolve_package(platform, frozen.gym.id, frozen.gym.version)
    if package.package_hash != frozen.gym.package_hash:
        raise Conflict(
            f"Gym {frozen.gym.id}@{frozen.gym.version} has changed since this run (package hash differs); "
            "an exact re-run is not possible. Re-run with the current config instead."
        )
    if not frozen.model.is_scripted and (not frozen.model.model_ref or await session.get(ModelEntry, frozen.model.model_ref) is None):
        raise Conflict("The model of this run was deleted, so its credentials are gone. Re-create the model and run the task again.")
    initial_state = frozen.task.get("initial_state") or {}
    if initial_state.get("type") == "snapshot" and not platform.envs.store.exists(initial_state.get("snapshot_id", "")):
        raise Conflict("The initial-state snapshot of this run is no longer stored.")
    config = dict(source.config_snapshot)
    config.update(system_message_assembled="", tools_exposed=[], initial_state_hash=None, frozen_at=utcnow().isoformat())
    config["model"] = {**config["model"], "resolved_version": None, "effective_tool_mode": None}
    config["refrozen_from"] = source.id
    run = _new_run(config, frozen.task, frozen.model, task_id=source.task_id, actor=actor, rerun_of=source.id)
    session.add(run)
    await session.flush()
    return run


# --------------------------------------------------------------------------- queries
def apply_filters(
    statement: Any,
    *,
    q: str | None = None,
    status: str | None = None,
    gym_id: str | None = None,
    model_id: str | None = None,
    task_id: str | None = None,
    batch_id: str | None = None,
    difficulty: str | None = None,
    category: str | None = None,
    benchmark: str | None = None,
    provider: str | None = None,
    success: bool | None = None,
    scripted: str = "include",
    since: datetime | None = None,
    until: datetime | None = None,
    run_ids: list[str] | None = None,
) -> Any:
    """Narrow a ``select`` over :class:`Run`. ``scripted`` is ``include`` | ``exclude`` | ``only``."""
    if q:
        like = f"%{q.strip().lower()}%"
        statement = statement.where(
            or_(func.lower(Run.task_name).like(like), func.lower(Run.id).like(like), func.lower(Run.model_display_name).like(like))
        )
    if status == "active":
        statement = statement.where(Run.status.in_(ACTIVE))
    elif status == "finished":
        statement = statement.where(Run.status.in_(tuple(TERMINAL)))
    elif status:
        statement = statement.where(Run.status == status)
    for column, value in (
        (Run.gym_id, gym_id),
        (Run.model_id, model_id),
        (Run.task_id, task_id),
        (Run.batch_id, batch_id),
        (Run.difficulty, difficulty),
        (Run.category, category),
        (Run.benchmark, benchmark),
        (Run.provider, provider),
    ):
        if value:
            statement = statement.where(column == value)
    if success is not None:
        statement = statement.where(Run.success.is_(success))
    if scripted == "exclude":
        statement = statement.where(Run.is_scripted.is_(False))
    elif scripted == "only":
        statement = statement.where(Run.is_scripted.is_(True))
    if since:
        statement = statement.where(Run.created_at >= since)
    if until:
        statement = statement.where(Run.created_at <= until)
    if run_ids is not None:
        statement = statement.where(Run.id.in_(run_ids))
    return statement


async def list_runs(session: AsyncSession, *, sort: str = "created", page: int | None = None, page_size: int | None = None, **filters: Any) -> Page[Run]:
    statement = apply_filters(select(Run), **filters)
    return await paginate(session, statement.order_by(SORTS.get(sort, SORTS["created"]), Run.id.desc()), page, page_size)


RECORD_COLUMNS = (
    Run.id, Run.task_id, Run.task_name, Run.gym_id, Run.gym_version, Run.model_id, Run.model_label, Run.model_display_name,
    Run.provider, Run.is_scripted, Run.status, Run.success, Run.terminal_reward, Run.shaped_reward, Run.steps, Run.tool_calls,
    Run.tokens_in, Run.tokens_out, Run.estimated_cost, Run.duration_ms, Run.difficulty, Run.category, Run.benchmark,
    Run.batch_id, Run.repeat_index, Run.seed, Run.termination_reason, Run.created_at, Run.started_at, Run.finished_at,
)  # fmt: skip
MAX_RECORDS = 50_000


async def load_records(session: AsyncSession, *, with_verifiers: bool = False, limit: int = MAX_RECORDS, **filters: Any) -> list[dict[str, Any]]:
    """Light-weight run records (plain dicts) for metrics, analytics and result exports, newest first.

    ``with_verifiers`` adds each run's verifier results (needed for failure breakdowns).
    """
    columns = RECORD_COLUMNS + ((Run.outcome,) if with_verifiers else ())
    statement = apply_filters(select(*columns), **filters).order_by(Run.id.desc()).limit(limit)
    records = []
    for row in (await session.execute(statement)).all():
        record = {column.key: value for column, value in zip(RECORD_COLUMNS, row, strict=False)}
        if with_verifiers:
            record["verifier_results"] = (row[-1] or {}).get("verifier_results") or []
        records.append(record)
    return records


async def refresh_batch_progress(session: AsyncSession, batch_id: str) -> int:
    """Recount the finished runs of a batch (the counter is derived, never incremented blindly)."""
    finished = int(
        await session.scalar(select(func.count()).select_from(Run).where(Run.batch_id == batch_id, Run.status.in_(tuple(TERMINAL)))) or 0
    )
    await session.execute(update(Batch).where(Batch.id == batch_id).values(completed_runs=finished))
    return finished


def serialize(run: Run, *, full: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": run.id,
        "task_id": run.task_id,
        "task_name": run.task_name,
        "gym_id": run.gym_id,
        "gym_version": run.gym_version,
        "model_id": run.model_id,
        "model_label": run.model_label,
        "model_display_name": run.model_display_name,
        "provider": run.provider,
        "is_scripted": run.is_scripted,
        "status": run.status,
        "control": run.control,
        "batch_id": run.batch_id,
        "repeat_index": run.repeat_index,
        "rerun_of": run.rerun_of,
        "seed": run.seed,
        "difficulty": run.difficulty,
        "category": run.category,
        "benchmark": run.benchmark,
        "termination_reason": run.termination_reason,
        "success": run.success,
        "terminal_reward": run.terminal_reward,
        "shaped_reward": run.shaped_reward,
        "steps": run.steps,
        "tool_calls": run.tool_calls,
        "tokens_in": run.tokens_in,
        "tokens_out": run.tokens_out,
        "estimated_cost": run.estimated_cost,
        "duration_ms": run.duration_ms,
        "last_seq": run.last_seq,
        "env_instance_id": run.env_instance_id,
        "initial_state_hash": run.initial_state_hash,
        "final_state_hash": run.final_state_hash,
        "created_at": run.created_at,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "error": run.error,
    }
    if full:
        data["config"] = run.config_snapshot
        data["outcome"] = run.outcome
        data["evaluation"] = run.evaluation
    return data


# --------------------------------------------------------------------------- control
async def control_run(platform: PlatformContext, session: AsyncSession, run_id: str, action: str) -> Run:
    """Pause / resume (between steps), stop (graceful, then evaluate) or cancel (no evaluation)."""
    if action not in CONTROL_ACTIONS:
        raise Invalid(f"action must be one of {', '.join(CONTROL_ACTIONS)}", details={"field": "action"})
    run = await get_run(session, run_id)
    if run.status in TERMINAL:
        raise Conflict(f"The run has already finished ({run.status}).")
    if run.status == "queued":
        if action in ("stop", "cancel"):
            # Nothing has happened yet: there is no state to evaluate.
            run.status = "cancelled"
            run.control = "cancel"
            run.termination_reason = "cancelled"
            run.finished_at = utcnow()
            await session.flush()
            if run.batch_id:
                await refresh_batch_progress(session, run.batch_id)
        else:
            raise Conflict("The run has not started yet; it can only be cancelled.")
    elif action == "pause":
        if run.control in ("stop", "cancel"):
            raise Conflict(f"A {run.control} was already requested.")
        run.control = "pause"
    elif action == "resume":
        if run.control != "pause":
            raise Conflict("The run is not paused.")
        run.control = "none"
    else:
        if run.control == "cancel" and action == "stop":
            raise Conflict("A cancel was already requested.")
        run.control = action
    await session.flush()
    return run


async def notify(platform: PlatformContext, run_id: str) -> None:
    await platform.bus.publish(run_channel(run_id), {"run_id": run_id})


# --------------------------------------------------------------------------- events
async def events_after(session: AsyncSession, run_id: str, after_seq: int = 0, limit: int = 1000) -> list[dict[str, Any]]:
    statement = select(RunEvent.payload).where(RunEvent.run_id == run_id, RunEvent.seq > after_seq).order_by(RunEvent.seq).limit(limit)
    return [dict(payload) for payload in (await session.scalars(statement)).all()]


async def stream(platform: PlatformContext, run_id: str, after_seq: int = 0, *, heartbeat_seconds: float = 15.0) -> AsyncIterator[dict[str, Any]]:
    """Live event feed (D-10): replay from the database after ``after_seq``, then follow.

    The database is the source of truth; the bus only wakes this loop up, so reconnecting with the last
    seen sequence number never loses or repeats an event. Yields ``{"kind": "event" | "status" | "ping" |
    "end", ...}``.
    """
    last_seq = after_seq
    last_status: str | None = None
    idle = 0.0
    async with platform.bus.subscribe(run_channel(run_id)) as subscription:
        while True:
            async with platform.sessions() as session:
                run = await session.get(Run, run_id)
                if run is None:
                    yield {"kind": "end", "reason": "not_found"}
                    return
                events = await events_after(session, run_id, last_seq)
                status = run.status
                summary = serialize(run)
            for event in events:
                last_seq = max(last_seq, int(event.get("seq", 0)))
                yield {"kind": "event", "seq": event.get("seq"), "event": event}
            if status != last_status or events:
                last_status = status
                yield {"kind": "status", "run": summary}
                idle = 0.0
            if status in TERMINAL and not events:
                yield {"kind": "end", "reason": status, "last_seq": last_seq}
                return
            if events:
                continue
            woken = await subscription.wait(1.0)
            if not woken:
                idle += 1.0
                if idle >= heartbeat_seconds:
                    idle = 0.0
                    yield {"kind": "ping"}
