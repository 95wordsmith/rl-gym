"""Explicit environment instances: Tool Explorer sessions and the HTTP episode API (spec §3.1, §5, §18).

Each instance is its own isolated database on the data volume. Instances that belong to a run are
read-only here: nothing in this module can step, reset or delete a run's database.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any, TypeVar

from pydantic import ValidationError
from rlgym_core import EpisodeConfig, InitialStateRef, Limits, TaskDefinition, parse_action
from rlgym_envruntime import (
    Environment,
    EpisodeConfigError,
    EpisodeStateError,
    InstanceNotFound,
    context_values,
    display_name,
    environment_samples,
)
from rlgym_evaluation import make_task_evaluator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import new_id, utcnow
from ..errors import Conflict, Invalid, NotFound
from ..gym_mgmt.service import explorable_package
from ..models import EnvInstance, Task, User
from ..task_mgmt import service as tasks
from . import browse

T = TypeVar("T")
USER_KINDS = ("explorer", "api", "recording")
#: Instances a person may step, reset and delete. The task form's working copies are among them, but they are
#: made by the task workbench and not listed with the Tool Explorer's.
OWN_KINDS = (*USER_KINDS, "workbench")
#: Copies whose content the person working on them must not see (the author of a training conversation sees
#: what a model would see). They cannot be reached by instance id; their own module decides who looks.
PRIVATE_KINDS = ("sft",)
#: Generous limits for manually driven instances; a task attached to the instance brings its own.
EXPLORER_LIMITS = Limits(max_steps=1000, max_tool_calls=5000, max_seconds=86400, max_tokens=1_000_000_000)


def instance_lock(platform: PlatformContext, instance_id: str) -> asyncio.Lock:
    locks: dict[str, asyncio.Lock] = platform.extras.setdefault("instance_locks", {})
    return locks.setdefault(instance_id, asyncio.Lock())


async def get_row(session: AsyncSession, instance_id: str, *, private: bool = False) -> EnvInstance:
    row = await session.get(EnvInstance, instance_id)
    if row is None or row.status == "deleted" or (row.kind in PRIVATE_KINDS and not private):
        raise NotFound(f"Environment instance {instance_id!r} was not found.")
    return row


def _require_user_instance(row: EnvInstance) -> None:
    if row.kind not in OWN_KINDS:
        owner = "a chat session" if row.kind == "chat" else "a run"
        raise Conflict(f"This environment belongs to {owner}, which nobody else may change. Create a separate instance to explore.")


async def _task_for(platform: PlatformContext, session: AsyncSession, row: EnvInstance) -> TaskDefinition | None:
    if not row.task_id:
        return None
    task_row = await session.get(Task, row.task_id)
    if task_row is None:
        return None
    definition, package = await tasks.pin_definition(platform, session, tasks.definition_of(task_row))
    resolved, _ = await tasks.resolve_initial_state(platform, session, definition.initial_state, package)
    definition.initial_state = resolved
    return definition


async def with_env(platform: PlatformContext, instance_id: str, task: TaskDefinition | None, work: Callable[[Environment], T]) -> T:
    """Open the instance, run blocking ``work`` in a thread (serialised per instance), release the file."""

    def run() -> T:
        try:
            evaluator = make_task_evaluator(task, python_runner=platform.python_runner) if task is not None else None
            env = platform.envs.open(instance_id, evaluator=evaluator)
        except InstanceNotFound:
            raise NotFound(f"Environment instance {instance_id!r} no longer exists on disk.") from None
        try:
            return work(env)
        except EpisodeStateError as exc:
            raise Conflict(str(exc), details={"code": exc.code}) from exc
        except EpisodeConfigError as exc:
            raise Invalid(str(exc)) from exc
        finally:
            env.release()

    async with instance_lock(platform, instance_id):
        return await asyncio.to_thread(run)


def _recorded_start(env: Environment) -> dict[str, Any]:
    """What the instance's present episode was started with (empty when it was never reset)."""
    try:
        status = env.status
    except EpisodeStateError:
        return {}
    return {"initial_state": status.initial_state, "seed": status.seed, "config": status.config}


def _episode_config(data: dict[str, Any] | None, task: TaskDefinition | None) -> EpisodeConfig:
    if task is not None and not data:
        from rlgym_agent import episode_config_for

        config = episode_config_for(task, validate_outputs=True)
        config.enforce_step_limit = True
        return config
    payload = {"limits": EXPLORER_LIMITS.model_dump(), "enforce_step_limit": False, "validate_outputs": True, **(data or {})}
    try:
        return EpisodeConfig.model_validate(payload)
    except ValidationError as exc:
        raise Invalid(f"Invalid episode_config: {exc.errors(include_url=False, include_input=False)[0]['msg']}") from exc


def _initial_ref(data: dict[str, Any] | None) -> InitialStateRef:
    try:
        return InitialStateRef.model_validate(data or {})
    except ValidationError as exc:
        raise Invalid(f"Invalid initial_state: {exc.errors(include_url=False, include_input=False)[0]['msg']}") from exc


# --------------------------------------------------------------------------- lifecycle
async def create_instance(
    platform: PlatformContext,
    session: AsyncSession,
    actor: User | None,
    *,
    gym_id: str | None = None,
    version: str | None = None,
    label: str = "",
    kind: str = "explorer",
    seed: int | None = None,
    initial_state: dict[str, Any] | None = None,
    episode_config: dict[str, Any] | None = None,
    task_id: str | None = None,
) -> dict[str, Any]:
    """Create an isolated instance and reset it. With ``task_id`` the task's initial state, principal, tool
    policy and verifiers apply (oracle recording, external RL trainers that want the task reward)."""
    if kind not in USER_KINDS:
        raise Invalid(f"kind must be one of {', '.join(USER_KINDS)}", details={"field": "kind"})
    task: TaskDefinition | None = None
    if task_id:
        task_row = await tasks.get_task(session, task_id)
        task, package = await tasks.pin_definition(platform, session, tasks.definition_of(task_row))
        resolved, _ = await tasks.resolve_initial_state(platform, session, task.initial_state, package)
        task.initial_state = resolved
        ref = resolved if initial_state is None else None
        seed = task.episode.seed if seed is None else seed
    else:
        if not gym_id:
            raise Invalid("gym_id or task_id is required.", details={"field": "gym_id"})
        package = await explorable_package(platform, session, gym_id, version)
        ref = None
    if ref is None:
        ref, _ = await tasks.resolve_initial_state(platform, session, _initial_ref(initial_state), package)
    config = _episode_config(episode_config, task)
    instance_id = f"env_{new_id().lower()}"
    row = EnvInstance(
        id=instance_id,
        gym_id=package.id,
        gym_version=package.version,
        kind=kind,
        label=label.strip()[:200] or f"{package.manifest.name} — {kind}",
        task_id=task_id,
        created_by=actor.id if actor else None,
    )

    def work() -> dict[str, Any]:
        evaluator = make_task_evaluator(task, python_runner=platform.python_runner) if task is not None else None
        env = platform.envs.create(package.id, package.version, instance_id=instance_id, kind=kind, label=row.label, evaluator=evaluator)
        try:
            observation = env.reset(seed=seed or 0, initial_state=ref, episode_config=config)
            return {"observation": observation.model_dump(mode="json"), "episode": episode_info(env)}
        except EpisodeConfigError as exc:
            env.release()
            platform.envs.delete(instance_id)
            raise Invalid(str(exc)) from exc
        finally:
            env.release()

    result = await asyncio.to_thread(work)
    session.add(row)
    await session.flush()
    return {"instance": serialize(row), **result}


async def reset_instance(
    platform: PlatformContext,
    session: AsyncSession,
    instance_id: str,
    *,
    seed: int | None = None,
    initial_state: dict[str, Any] | None = None,
    episode_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Start the instance's episode again.

    Whatever is not given — starting state, seed, episode settings — stays what the instance was last
    started with, so a plain reset returns a session to *its own* initial state: the seed database or
    snapshot it was created from, not whatever the gym's default happens to be now.
    """
    row = await get_row(session, instance_id)
    _require_user_instance(row)
    task = await _task_for(platform, session, row)
    package = await explorable_package(platform, session, row.gym_id, row.gym_version)
    recorded: dict[str, Any] = {}
    if task is None and (initial_state is None or seed is None or episode_config is None):
        recorded = await with_env(platform, instance_id, None, _recorded_start)
    if initial_state is None and task is not None:
        ref = task.initial_state
    else:
        wanted = initial_state if initial_state is not None else recorded.get("initial_state")
        try:
            ref, _ = await tasks.resolve_initial_state(platform, session, _initial_ref(wanted), package)
        except Invalid as exc:
            if initial_state is not None:
                raise
            raise Invalid(
                f"This instance cannot be reset to its starting state: {exc.message} Choose a starting state for the reset, or create a new instance.",
                details={"initial_state": wanted},
            ) from exc
    if episode_config is None and recorded.get("config") is not None:
        config = recorded["config"]
    else:
        config = _episode_config(episode_config, task)
    if seed is None:
        seed = task.episode.seed if task is not None else recorded.get("seed", 0)

    def work(env: Environment) -> dict[str, Any]:
        observation = env.reset(seed=seed or 0, initial_state=ref, episode_config=config)
        return {"observation": observation.model_dump(mode="json"), "episode": episode_info(env)}

    result = await with_env(platform, instance_id, task, work)
    row.status = "active"
    row.last_used_at = utcnow()
    return result


async def step_instance(platform: PlatformContext, session: AsyncSession, instance_id: str, action: Any) -> dict[str, Any]:
    """One ``step()`` of the uniform episode interface. Returns the spec's ``StepResult``."""
    row = await get_row(session, instance_id)
    _require_user_instance(row)
    try:
        parsed = parse_action(action)
    except ValidationError as exc:
        raise Invalid(
            "The action must be {tool_name, arguments} or {type: 'final_answer', content}.",
            details={"errors": exc.errors(include_url=False, include_input=False)[:3]},
        ) from exc
    task = await _task_for(platform, session, row)

    def work(env: Environment) -> dict[str, Any]:
        result = env.step(parsed)
        return {**result.model_dump(mode="json"), "episode": episode_info(env)}

    result = await with_env(platform, instance_id, task, work)
    row.last_used_at = utcnow()
    if result["terminated"] or result["truncated"]:
        row.status = "finished"
    return result


async def close_instance(platform: PlatformContext, session: AsyncSession, instance_id: str) -> dict[str, Any]:
    row = await get_row(session, instance_id)
    _require_user_instance(row)

    def work(env: Environment) -> dict[str, Any]:
        env.close()
        return {"closed": True}

    result = await with_env(platform, instance_id, None, work)
    row.status = "finished"
    row.last_used_at = utcnow()
    return result


async def delete_instance(platform: PlatformContext, session: AsyncSession, instance_id: str) -> None:
    row = await get_row(session, instance_id)
    _require_user_instance(row)
    async with instance_lock(platform, instance_id):
        await asyncio.to_thread(platform.envs.delete, instance_id)
    row.status = "deleted"
    row.deleted_at = utcnow()
    platform.extras.get("instance_locks", {}).pop(instance_id, None)


async def list_instances(
    session: AsyncSession, *, kind: str | None = None, gym_id: str | None = None, include_runs: bool = False
) -> list[EnvInstance]:
    statement = (
        select(EnvInstance)
        .where(EnvInstance.status != "deleted", EnvInstance.kind.notin_(PRIVATE_KINDS))
        .order_by(EnvInstance.last_used_at.desc(), EnvInstance.created_at.desc())
    )
    if kind:
        statement = statement.where(EnvInstance.kind == kind)
    elif not include_runs:
        statement = statement.where(EnvInstance.kind.in_(USER_KINDS))
    if gym_id:
        statement = statement.where(EnvInstance.gym_id == gym_id)
    return list((await session.scalars(statement.limit(500))).all())


# --------------------------------------------------------------------------- inspection (any instance, read-only)
def episode_info(env: Environment) -> dict[str, Any]:
    try:
        status = env.status
    except EpisodeStateError:
        return {"status": "not_reset"}
    return {
        "status": status.status,
        "step_index": status.step_index,
        "tool_calls": status.tool_calls,
        "seed": status.seed,
        "termination_reason": status.termination_reason,
        "current_time": env.clock().now().isoformat().replace("+00:00", "Z"),
        "initial_state": status.initial_state,
        "initial_snapshot_hash": status.initial_snapshot_hash,
        "final_snapshot_hash": status.final_snapshot_hash,
        "principal": {"name": display_name(env.principal.record), **env.describe()["principal"], "context": context_values(env.package, env.principal.record)},
        "writes_allowed": status.config.tool_policy.allow_writes,
        "tools": [spec.name for spec in env.tool_specs()],
        "shaping_total": status.shaping_total,
    }


async def instance_detail(platform: PlatformContext, session: AsyncSession, instance_id: str) -> dict[str, Any]:
    row = await get_row(session, instance_id)
    episode = await with_env(platform, instance_id, None, episode_info)
    return {"instance": serialize(row), "episode": episode}


async def instance_trajectory(platform: PlatformContext, session: AsyncSession, instance_id: str) -> dict[str, Any]:
    """The instance's recorded tool calls, plus the same calls in oracle-solution form (spec §14-I)."""
    await get_row(session, instance_id)
    steps = await with_env(platform, instance_id, None, lambda env: env.trajectory())
    oracle = [{"tool_name": step["tool_name"], "arguments": step["arguments"]} for step in steps if step.get("status") == "ok"]
    return {"steps": steps, "oracle_solution": oracle, "skipped_failed_calls": len(steps) - len(oracle)}


async def instance_tool_samples(platform: PlatformContext, session: AsyncSession, instance_id: str, tool_name: str) -> dict[str, Any]:
    """Ready-made arguments for one tool, tried on the instance's current state (each trial call is undone)."""
    await get_row(session, instance_id)

    def work(env: Environment) -> dict[str, Any]:
        try:
            return environment_samples(env, tool_name)
        except KeyError:
            raise NotFound(f"Gym {env.package.id!r} has no tool {tool_name!r}.") from None

    return await with_env(platform, instance_id, None, work)


async def instance_snapshot(platform: PlatformContext, session: AsyncSession, instance_id: str) -> dict[str, Any]:
    """``state_snapshot()`` of the episode interface: content-addressed snapshot of the current state."""
    await get_row(session, instance_id)
    ref = await with_env(platform, instance_id, None, lambda env: env.state_snapshot())
    return ref.model_dump(mode="json", exclude={"uri"})


async def instance_diff(
    platform: PlatformContext, session: AsyncSession, instance_id: str, *, max_rows: int = 500, private: bool = False
) -> dict[str, Any]:
    await get_row(session, instance_id, private=private)
    diff = await with_env(platform, instance_id, None, lambda env: env.diff(max_rows=max_rows))
    return diff.model_dump(mode="json")


def browse_state(
    platform: PlatformContext,
    db: Any,
    package: Any,
    initial_hash: str | None,
    *,
    table: str | None = None,
    view_id: str | None = None,
    page: int = 1,
    page_size: int = 50,
    only_changed: bool = False,
) -> dict[str, Any]:
    """Overview, one table page or one view page of a gym database, with change markers against
    ``initial_hash`` (the state the episode started from). Blocking."""
    index: dict[str, dict[str, dict[str, Any]]] = {}
    summary: dict[str, Any] = {"tables": {}, "total_changes": 0}
    if initial_hash and platform.envs.store.exists(initial_hash):
        initial = platform.envs.store.open(initial_hash)
        try:
            diff, index = browse.change_index(initial.db, db)
            summary = diff.summary.model_dump()
        finally:
            initial.close()
    if table is not None:
        return browse.table_page(db, table, page=page, page_size=page_size, changes=index.get(table, {}), only_changed=only_changed)
    if view_id is not None:
        view = next((candidate for candidate in package.views if candidate.id == view_id), None)
        if view is None:
            raise NotFound(f"View {view_id!r} is not defined by gym {package.id}.")
        return browse.view_page(db, view, page=page, page_size=page_size, changes=index.get(view.base_table, {}))
    schema = browse.schema(db)
    per_table = summary.get("tables", {})
    return {
        "tables": [
            {
                "name": info["name"],
                "row_count": info["row_count"],
                "primary_key": info["primary_key"],
                "changes": per_table.get(info["name"], {"inserted": 0, "updated": 0, "deleted": 0}),
            }
            for info in schema["tables"]
        ],
        "views": [{"id": view.id, "label": view.label, "description": view.description, "base_table": view.base_table} for view in package.views],
        "diff_summary": summary,
        "initial_state_hash": initial_hash,
    }


async def instance_state(
    platform: PlatformContext,
    session: AsyncSession,
    instance_id: str,
    *,
    table: str | None = None,
    view_id: str | None = None,
    page: int = 1,
    page_size: int = 50,
    only_changed: bool = False,
    private: bool = False,
) -> dict[str, Any]:
    await get_row(session, instance_id, private=private)
    return await with_env(
        platform,
        instance_id,
        None,
        lambda env: browse_state(
            platform, env.db, env.package, env.status.initial_snapshot_hash, table=table, view_id=view_id, page=page, page_size=page_size, only_changed=only_changed
        ),
    )


def serialize(row: EnvInstance) -> dict[str, Any]:
    return {
        "id": row.id,
        "gym_id": row.gym_id,
        "gym_version": row.gym_version,
        "kind": row.kind,
        "label": row.label,
        "run_id": row.run_id,
        "task_id": row.task_id,
        "status": row.status,
        "created_at": row.created_at,
        "last_used_at": row.last_used_at,
    }
