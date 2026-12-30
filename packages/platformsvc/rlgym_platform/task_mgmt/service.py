"""Tasks: CRUD, search, instruction preview, verifier dry-runs."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from rlgym_agent import assemble_system_message, episode_config_for
from rlgym_core import InitialStateRef, TaskDefinition, content_hash, parse_iso, to_iso
from rlgym_envruntime import (
    SUBMIT_TOOL_SPEC,
    EpisodeConfigError,
    GymPackage,
    GymPackageError,
    SeedNotFound,
    context_values,
    open_sqlite,
    principal_summary,
    read_seed_info,
)
from rlgym_envruntime.sqlguard import SqlGuardError, assert_read_only_sql
from rlgym_evaluation import evaluate_snapshots
from rlgym_toolexec import ToolExecutor
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..errors import Conflict, Invalid, NotFound
from ..gym_mgmt.service import resolve_package, runnable_package
from ..models import Database, ModelEntry, Run, Snapshot, Task, TaskReview, User
from ..paging import Page, paginate

SORTS = {
    "updated": Task.updated_at.desc(),
    "created": Task.created_at.desc(),
    "name": Task.name.asc(),
    "difficulty": Task.difficulty.asc(),
}


# --------------------------------------------------------------------------- definitions
def parse_definition(data: Any) -> TaskDefinition:
    if not isinstance(data, dict):
        raise Invalid("The task definition must be a JSON object.")
    try:
        return TaskDefinition.model_validate(data)
    except ValidationError as exc:
        errors = [
            {"path": ".".join(str(part) for part in error["loc"]), "message": error["msg"]}
            for error in exc.errors(include_url=False, include_input=False)
        ]
        summary = "; ".join(f"{e['path']}: {e['message']}" for e in errors[:5])
        raise Invalid(f"The task definition is invalid: {summary}", details={"errors": errors}) from exc


async def pin_definition(platform: PlatformContext, session: AsyncSession, definition: TaskDefinition) -> tuple[TaskDefinition, GymPackage]:
    """Copy of ``definition`` with the gym version fixed to the version it will actually run on."""
    package = await runnable_package(platform, session, definition.gym.id, definition.gym.version)
    pinned = definition.model_copy(deep=True)
    pinned.gym.version = package.version
    return pinned, package


def gym_problems(definition: TaskDefinition, package: GymPackage) -> list[str]:
    """Static mismatches between a task and its gym."""
    names = set(package.registry.names())
    problems = []
    policy = definition.tool_policy
    for label, listed in (("allowed_tools", policy.allowed_tools or []), ("denied_tools", policy.denied_tools)):
        unknown = sorted(set(listed) - names)
        if unknown:
            problems.append(f"tool_policy.{label}: unknown tool(s) for gym {package.id}: {', '.join(unknown)}")
    for action in definition.oracle_solution or []:
        if action.tool_name not in names and action.tool_name != SUBMIT_TOOL_SPEC.name:
            problems.append(f"oracle_solution: unknown tool {action.tool_name!r}")

    # Verifier SQL is executed read-only whatever it says; reject writes at save time so the author
    # gets a field error instead of a verifier error during validation.
    def walk(verifiers: Any) -> None:
        for verifier in verifiers or []:
            query = getattr(verifier, "query", None)
            if isinstance(query, str):
                try:
                    assert_read_only_sql(query, package.manifest.database.engine)
                except SqlGuardError as exc:
                    problems.append(f"verifiers.{verifier.id}.query: {exc}")
            walk(getattr(verifier, "verifiers", None))

    walk(definition.verifiers)
    return problems


async def resolve_initial_state(
    platform: PlatformContext, session: AsyncSession, ref: InitialStateRef, package: GymPackage
) -> tuple[InitialStateRef, str | None]:
    """Turn a platform-level reference into a snapshot-hash reference the environment runtime understands."""
    if ref.type == "gym_default":
        return ref, None
    if ref.type == "seed_database":
        # A named seed database of the gym: the runtime resolves it to that seed's template.
        try:
            platform.envs.seeds.get(package, ref.seed_id)
        except SeedNotFound:
            raise Invalid(f"Gym {package.id!r} has no seed database {ref.seed_id!r}.", details={"field": "initial_state.seed_id"}) from None
        return ref, None
    store = platform.envs.store
    snapshot_hash: str | None = None
    if ref.type == "snapshot":
        row = await session.get(Snapshot, ref.snapshot_id) if ref.snapshot_id and len(ref.snapshot_id) == 26 else None
        if row is not None and row.gym_id and row.gym_id != package.id:
            raise Invalid(f"Snapshot {row.label or row.id} belongs to gym {row.gym_id!r}, not {package.id!r}.")
        snapshot_hash = row.snapshot_hash if row is not None else ref.snapshot_id
    elif ref.type == "uploaded_database":
        database = await session.get(Database, ref.database_id)
        if database is None:
            raise Invalid(f"Database {ref.database_id!r} was not found.")
        if database.kind not in ("sqlite_upload", "sql_dump") or not database.file_name:
            raise Invalid("Only SQLite databases (uploads or imported SQL dumps) can be used as an initial state.")
        path = platform.settings.databases_dir / database.file_name
        if not database.content_hash or not store.exists(database.content_hash):
            snapshot = await asyncio.to_thread(store.put_sqlite, path, gym_id=package.id, gym_version=package.version)
            database.content_hash = snapshot.snapshot_hash
        snapshot_hash = database.content_hash
    elif ref.type == "previous_run_final_state":
        run = await session.get(Run, ref.run_id)
        if run is None:
            raise Invalid(f"Run {ref.run_id!r} was not found.")
        if run.gym_id != package.id:
            raise Invalid(f"Run {run.id} used gym {run.gym_id!r}, not {package.id!r}.")
        if not run.final_state_hash:
            raise Invalid(f"Run {run.id} has no final state snapshot (it was cancelled or failed before finishing).")
        snapshot_hash = run.final_state_hash
    if not snapshot_hash or not store.exists(snapshot_hash):
        raise Invalid("The referenced initial state is no longer available in the snapshot store.")
    return InitialStateRef(type="snapshot", snapshot_id=snapshot_hash), snapshot_hash


def _seed_of(ref: InitialStateRef | None) -> str | None:
    return ref.seed_id if ref is not None and ref.type == "seed_database" else None


def initial_path(platform: PlatformContext, package: GymPackage, snapshot_hash: str | None, ref: InitialStateRef | None = None) -> Path:
    """The database a task starts from: a stored snapshot, a named seed database or the gym's default."""
    if snapshot_hash:
        return platform.envs.store.require(snapshot_hash)
    try:
        return platform.envs.template_path(package, _seed_of(ref))
    except (GymPackageError, SeedNotFound) as exc:
        raise Invalid(f"The initial state of this task cannot be built: {exc}") from exc


# --------------------------------------------------------------------------- CRUD
async def get_task(session: AsyncSession, task_id: str) -> Task:
    task = await session.get(Task, task_id)
    if task is None:
        raise NotFound(f"Task {task_id!r} was not found.")
    return task


def definition_of(row: Task) -> TaskDefinition:
    data = dict(row.definition)
    data["id"] = row.id
    data.pop("validation_status", None)
    return TaskDefinition.model_validate(data)


def _apply(row: Task, definition: TaskDefinition) -> None:
    row.name = definition.name
    row.description = definition.description
    row.category = definition.category
    row.difficulty = definition.difficulty
    row.tags = list(definition.tags)
    row.benchmark = definition.benchmark or None
    row.gym_id = definition.gym.id
    row.gym_version = definition.gym.version
    row.definition = definition.model_dump(mode="json", exclude={"validation_status", "id"})


async def _check_model(session: AsyncSession, model_id: str | None) -> str | None:
    if not model_id:
        return None
    if await session.get(ModelEntry, model_id) is None:
        raise Invalid(f"Model {model_id!r} was not found.", details={"field": "default_model_id"})
    return model_id


async def _checked(platform: PlatformContext, session: AsyncSession, definition_data: Any) -> TaskDefinition:
    definition = parse_definition(definition_data)
    package = await runnable_package(platform, session, definition.gym.id, definition.gym.version)
    problems = gym_problems(definition, package)
    if problems:
        raise Invalid("; ".join(problems), details={"errors": problems})
    await resolve_initial_state(platform, session, definition.initial_state, package)
    return definition


async def create_task(
    platform: PlatformContext, session: AsyncSession, definition_data: Any, actor: User | None, *, default_model_id: str | None = None
) -> Task:
    definition = await _checked(platform, session, definition_data)
    row = Task(
        source="user",
        created_by=actor.id if actor else None,
        default_model_id=await _check_model(session, default_model_id),
        definition={},
        name="",
        gym_id="",
    )
    _apply(row, definition)
    session.add(row)
    await session.flush()
    return row


async def update_task(
    platform: PlatformContext,
    session: AsyncSession,
    task_id: str,
    definition_data: Any,
    *,
    default_model_id: str | None = None,
    set_model: bool = False,
) -> tuple[Task, bool]:
    """Returns ``(task, definition_changed)``; a changed definition resets the task to ``draft`` (§10)."""
    row = await get_task(session, task_id)
    if row.source == "builtin":
        raise Conflict("Built-in oracle tasks are read-only. Duplicate the task to edit a copy.")
    before = definition_of(row).definition_hash()
    definition = await _checked(platform, session, definition_data)
    _apply(row, definition)
    if set_model:
        row.default_model_id = await _check_model(session, default_model_id)
    changed = definition.definition_hash() != before
    if changed:
        row.validation_status = "draft"
        row.validation_report = None
    await session.flush()
    return row, changed


async def duplicate_task(session: AsyncSession, task_id: str, actor: User | None, *, name: str | None = None) -> Task:
    source = await get_task(session, task_id)
    definition = definition_of(source)
    definition.id = None
    definition.name = (name or f"{source.name} (copy)")[:200]
    # A copy starts unvalidated; leaving it in the source's benchmark would block that benchmark for everyone.
    definition.benchmark = None
    row = Task(
        source="user", created_by=actor.id if actor else None, default_model_id=source.default_model_id, definition={}, name="", gym_id=""
    )
    _apply(row, definition)
    session.add(row)
    await session.flush()
    return row


async def delete_task(session: AsyncSession, task_id: str) -> tuple[Task, bool]:
    """Tasks with runs are archived (runs keep their frozen copy); tasks without runs are removed.

    Returns ``(task, archived)``.
    """
    row = await get_task(session, task_id)
    if row.source == "builtin":
        raise Conflict("Built-in oracle tasks cannot be deleted.")
    has_runs = await session.scalar(select(func.count()).select_from(Run).where(Run.task_id == task_id))
    if has_runs:
        row.archived = True
    else:
        await session.execute(delete(TaskReview).where(TaskReview.task_id == task_id))
        await session.delete(row)
    await session.flush()
    return row, bool(has_runs)


async def list_tasks(
    session: AsyncSession,
    *,
    q: str | None = None,
    gym_id: str | None = None,
    difficulty: str | None = None,
    category: str | None = None,
    benchmark: str | None = None,
    validation_status: str | None = None,
    source: str | None = None,
    tag: str | None = None,
    model_id: str | None = None,
    run_status: str | None = None,
    include_archived: bool = False,
    sort: str = "updated",
    page: int | None = None,
    page_size: int | None = None,
) -> Page[Task]:
    statement = select(Task)
    if not include_archived:
        statement = statement.where(Task.archived.is_(False))
    if q:
        like = f"%{q.strip().lower()}%"
        statement = statement.where(
            or_(func.lower(Task.name).like(like), func.lower(Task.description).like(like), func.lower(Task.id).like(like))
        )
    for column, value in (
        (Task.gym_id, gym_id),
        (Task.difficulty, difficulty),
        (Task.category, category),
        (Task.benchmark, benchmark),
        (Task.validation_status, validation_status),
        (Task.source, source),
    ):
        if value:
            statement = statement.where(column == value)
    if model_id:
        ran = select(Run.id).where(Run.task_id == Task.id, Run.model_id == model_id).exists()
        statement = statement.where(or_(Task.default_model_id == model_id, ran))
    if run_status:
        statement = statement.where(select(Run.id).where(Run.task_id == Task.id, Run.status == run_status).exists())
    statement = statement.order_by(SORTS.get(sort, SORTS["updated"]), Task.id)
    if tag:
        # JSON containment differs per dialect; tags are few, so filter in Python.
        rows = [row for row in (await session.scalars(statement)).all() if tag in (row.tags or [])]
        page_no, size = max(1, page or 1), max(1, min(page_size or 50, 200))
        return Page(items=rows[(page_no - 1) * size : page_no * size], total=len(rows), page=page_no, page_size=size)
    return await paginate(session, statement, page, page_size)


async def facets(session: AsyncSession) -> dict[str, list[str]]:
    rows = (await session.execute(select(Task.category, Task.benchmark, Task.tags).where(Task.archived.is_(False)))).all()
    return {
        "categories": sorted({row[0] for row in rows if row[0]}),
        "benchmarks": sorted({row[1] for row in rows if row[1]}),
        "tags": sorted({tag for row in rows for tag in (row[2] or [])}),
    }


async def last_runs(session: AsyncSession, task_ids: list[str]) -> dict[str, dict[str, Any]]:
    """Most recent run per task (for list views)."""
    if not task_ids:
        return {}
    latest = select(Run.task_id, func.max(Run.id).label("run_id")).where(Run.task_id.in_(task_ids)).group_by(Run.task_id).subquery()
    rows = (await session.scalars(select(Run).join(latest, Run.id == latest.c.run_id))).all()
    counts = dict(
        (await session.execute(select(Run.task_id, func.count()).where(Run.task_id.in_(task_ids)).group_by(Run.task_id))).all()
    )
    return {
        run.task_id: {
            "run_id": run.id,
            "status": run.status,
            "success": run.success,
            "terminal_reward": run.terminal_reward,
            "model_label": run.model_label,
            "is_scripted": run.is_scripted,
            "created_at": run.created_at,
            "run_count": int(counts.get(run.task_id, 0)),
        }
        for run in rows
        if run.task_id
    }


def seed_identity(platform: PlatformContext, package: GymPackage, ref: InitialStateRef | None) -> str | None:
    """The seed database a task starts from, as a value that differs whenever that database is another one.

    ``None`` for starting states that are pinned by their content (a snapshot, an uploaded database, the
    final state of a run): those cannot change underneath a task. "The gym's default" can — an
    administrator may choose another default seed database at any time.
    """
    if ref is not None and ref.type not in ("gym_default", "seed_database"):
        return None
    wanted = ref.seed_id if ref is not None and ref.type == "seed_database" else None
    try:
        seed = platform.envs.seeds.get(package, wanted)
    except SeedNotFound:
        return f"{wanted}:missing"
    # A context configured for the database decides what its tools can reach: for a task it is other data.
    configured = platform.envs.seeds.context_default(package, seed.id)
    marker = "@" + content_hash(configured.model_dump(mode="json", exclude={"fallback_query"}))[:12] if configured else ""
    return f"{seed.id}:{seed.fingerprint or 'package'}{marker}"


def validated_on(report: dict[str, Any] | None) -> dict[str, Any] | None:
    """What a stored validation report says about the database the task was validated on, if anything."""
    recorded = (report or {}).get("validated_on")
    return recorded if isinstance(recorded, dict) and "seed" in recorded else None


def effective_validation(platform: PlatformContext, row: Task) -> tuple[str, bool]:
    """``(status, stale)``: a stored verdict only counts while the task, its gym and its starting database are unchanged (§10).

    A verdict — "validated" or "invalid" — was reached on one database. A task that starts from "the gym's
    default" has to be judged again when that default becomes a different seed database: the proof says
    nothing about the new data, and a task that could not be solved on the other data may be fine here.
    """
    if row.validation_status not in ("validated", "invalid"):
        return row.validation_status, False
    proven = row.validation_status == "validated"
    try:
        definition = definition_of(row)
        package = resolve_package(platform, row.gym_id, row.gym_version)
    except Exception:  # noqa: BLE001 - gym gone or definition no longer parses: a proof no longer counts
        return ("draft", True) if proven else (row.validation_status, False)
    current = seed_identity(platform, package, definition.initial_state)
    recorded = validated_on(row.validation_report)
    if recorded is not None:
        same_database = recorded["seed"] == current
    elif proven and definition.initial_state.type == "gym_default":
        # Validated before the starting database was recorded: "the default" was the package's own then.
        same_database = current == f"{package.manifest.database.default_seed().id}:package"
    else:
        same_database = True
    if not proven:
        return ("invalid", False) if same_database else ("draft", True)
    same_task = row.validated_definition_hash == definition.definition_hash() and row.validated_package_hash == package.package_hash
    return ("validated", False) if same_task and same_database else ("draft", True)


def serialize(platform: PlatformContext, row: Task, *, full: bool = True, last_run: dict[str, Any] | None = None) -> dict[str, Any]:
    status, stale = effective_validation(platform, row)
    report = row.validation_report or None
    data: dict[str, Any] = {
        "id": row.id,
        "name": row.name,
        "description": row.description,
        "category": row.category,
        "difficulty": row.difficulty,
        "tags": row.tags or [],
        "benchmark": row.benchmark,
        "gym_id": row.gym_id,
        "gym_version": row.gym_version,
        "default_model_id": row.default_model_id,
        "validation_status": status,
        "validation_stale": stale,
        "validation_pending": bool(report and report.get("pending")),
        "validated_at": row.validated_at,
        "source": row.source,
        "archived": row.archived,
        "has_oracle": bool(row.definition.get("oracle_solution")),
        "verifier_count": len(row.definition.get("verifiers") or []),
        "created_at": row.created_at,
        "updated_at": row.updated_at,
        "last_run": last_run,
    }
    if full:
        definition = dict(row.definition)
        definition["id"] = row.id
        definition["validation_status"] = status
        data["definition"] = definition
        data["validation_report"] = report
    return data


def export_with_proof(platform: PlatformContext, row: Task) -> dict[str, Any]:
    """The task together with what its validation saw: the golden solution's calls with the tools' outputs.

    ``proof.current`` says whether the verdict still counts: it does not once the task, its gym or its starting
    database changed after the replay. The definition under ``task`` is the same as the plain export's.
    """
    status, stale = effective_validation(platform, row)
    report = row.validation_report or {}
    return {
        "task": definition_of(row).model_dump(mode="json"),
        "proof": {
            "validation_status": status,
            "current": status == "validated" and not stale,
            "validated_at": row.validated_at.isoformat() if row.validated_at else None,
            "definition_hash": row.validated_definition_hash,
            "gym": report.get("gym_ref"),
            "gym_package_hash": row.validated_package_hash,
            "starting_database": (report.get("validated_on") or {}).get("seed"),
            "checks": [{"id": c.get("id"), "label": c.get("label"), "status": c.get("status"), "detail": c.get("detail")} for c in report.get("checks") or []],
            "golden_run": report.get("golden_run"),
        },
    }


# --------------------------------------------------------------------------- preview and verifier dry-run
def _preview(platform: PlatformContext, definition: TaskDefinition, package: GymPackage, snapshot_hash: str | None) -> dict[str, Any]:
    manifest = package.manifest
    handle = open_sqlite(initial_path(platform, package, snapshot_hash, definition.initial_state), read_only=True)
    try:
        # A database built from a seed knows its own start time and acting user (as Environment.reset does).
        seed_info = read_seed_info(handle.db)
        acting = platform.envs.principal_of(handle.db, package, definition.acting_principal_override)
        principal = {**principal_summary(acting), "context": context_values(package, acting.record)}
    except EpisodeConfigError as exc:
        raise Invalid(str(exc), details={"field": "acting_principal_override"}) from exc
    finally:
        handle.close()
    seed_time = parse_iso(seed_info["initial_time"]) if seed_info.get("initial_time") else None
    config = episode_config_for(definition)
    executor = ToolExecutor(package.registry, {}, limits=manifest.limits, policy=definition.tool_policy)
    specs = executor.tool_specs()
    if config.enable_submit_tool:
        specs.append(SUBMIT_TOOL_SPEC)
    current_time = to_iso(definition.episode.initial_time or seed_time or manifest.environment.initial_time)
    return {
        "system_message": assemble_system_message(
            definition.system_message,
            manifest=manifest,
            instructions=package.instructions,
            principal=principal,
            current_time=current_time,
            writes_allowed=definition.tool_policy.allow_writes,
            submit_tool_enabled=config.enable_submit_tool,
        ),
        "user_prompt": definition.user_prompt,
        "tools": [spec.model_dump() for spec in specs],
        "principal": principal,
        "current_time": current_time,
        "gym": {"id": package.id, "version": package.version},
    }


async def preview_instructions(platform: PlatformContext, session: AsyncSession, definition_data: Any) -> dict[str, Any]:
    """The fully assembled instructions exactly as the model will receive them (spec §14-D)."""
    definition, package = await pin_definition(platform, session, parse_definition(definition_data))
    _, snapshot_hash = await resolve_initial_state(platform, session, definition.initial_state, package)
    return await asyncio.to_thread(_preview, platform, definition, package, snapshot_hash)


def dry_run(
    platform: PlatformContext, definition: TaskDefinition, package: GymPackage, initial_hash: str, instance_id: str | None, *, answer: str | None = None
) -> dict[str, Any]:
    """Evaluate ``definition`` on a starting state, or on an instance as it is now.

    ``answer`` stands in for the final answer when the instance has none of its own: a conversation that was
    written by a person ends with a turn, not with the episode's "final answer" action.
    """
    store = platform.envs.store
    trajectory: list[dict[str, Any]] = []
    final_hash = initial_hash
    start = definition.episode.initial_time or package.manifest.environment.initial_time
    params: dict[str, Any] = {"episode_start": to_iso(start), "episode_end": to_iso(start), "seed": definition.episode.seed}
    final_answer = None
    if instance_id:
        env = platform.envs.open(instance_id)
        try:
            status = env.status
            if env.package.id != package.id:
                raise Invalid(f"Environment instance {instance_id} belongs to gym {env.package.id!r}, not {package.id!r}.")
            initial_hash = status.initial_snapshot_hash or initial_hash
            final_hash = env.state_snapshot().snapshot_hash
            trajectory = env.trajectory()
            params = {
                "episode_start": to_iso(status.initial_time),
                "episode_end": to_iso(env.clock().now()),
                "principal_id": env.principal.user_id,
                "seed": status.seed,
            }
            final_answer = status.final_answer if status.final_answer is not None else answer
        finally:
            env.release()
    initial = store.open(initial_hash)
    try:
        if "principal_id" not in params:
            # No instance: the episode would start from this database, with its own start time and acting user.
            seed_info = read_seed_info(initial.db)
            if definition.episode.initial_time is None and seed_info.get("initial_time"):
                params["episode_start"] = params["episode_end"] = to_iso(parse_iso(seed_info["initial_time"]))
            try:
                params["principal_id"] = platform.envs.principal_of(initial.db, package, definition.acting_principal_override).user_id
            except EpisodeConfigError as exc:
                raise Invalid(str(exc)) from exc
        final = store.open(final_hash)
        try:
            report = evaluate_snapshots(
                definition,
                initial=initial,
                final=final,
                trajectory=trajectory,
                params=params,
                package=package,
                python_runner=platform.python_runner,
                final_answer=final_answer,
                initial_hash=initial_hash,
                final_hash=final_hash,
            )
        finally:
            final.close()
    finally:
        initial.close()
    return {
        "report": report.model_dump(mode="json"),
        "against": "environment_instance" if instance_id else "initial_state",
        "instance_id": instance_id,
        "tool_calls_considered": len(trajectory),
    }


async def test_verifiers(
    platform: PlatformContext, session: AsyncSession, definition_data: Any, *, instance_id: str | None = None
) -> dict[str, Any]:
    """"Test verifiers against current state" (spec §14-H).

    Without an instance the verifiers run against the unmodified initial state — which is also what the
    "not trivially passing" validation check looks at. With a Tool Explorer instance they run against its
    current state and its recorded tool calls.
    """
    definition, package = await pin_definition(platform, session, parse_definition(definition_data))
    _, snapshot_hash = await resolve_initial_state(platform, session, definition.initial_state, package)

    def work() -> dict[str, Any]:
        store = platform.envs.store
        initial_hash = snapshot_hash
        if initial_hash is None:
            template = initial_path(platform, package, None, definition.initial_state)
            initial_hash = store.known_initial(template)
            if initial_hash is None or not store.exists(initial_hash):
                initial_hash = store.put_sqlite(template, gym_id=package.id, gym_version=package.version).snapshot_hash
        return dry_run(platform, definition, package, initial_hash, instance_id)

    return await asyncio.to_thread(work)
