"""Snapshots: named, content-addressed copies of gym databases (spec §5, §19).

A snapshot row is a *name* for a blob in the content-addressed store; several rows may point at the same
blob (identical states have identical hashes). Blobs are only removed when nothing references them.
"""

from __future__ import annotations

import asyncio
from typing import Any

from rlgym_envruntime import DbHandle, compute_diff
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..errors import Conflict, Invalid, NotFound
from ..gym_mgmt.service import explorable_package, resolve_package
from ..models import Run, Snapshot, Task, User
from ..paging import Page, paginate
from . import browse, instances
from . import service as databases

SOURCES = ("manual", "run_final", "gym_template", "database", "instance")


async def get_snapshot(session: AsyncSession, snapshot_id: str) -> Snapshot:
    """Look a snapshot up by row id or by content hash (the newest row with that hash)."""
    row = await session.get(Snapshot, snapshot_id)
    if row is None:
        statement = select(Snapshot).where(Snapshot.snapshot_hash == snapshot_id).order_by(Snapshot.created_at.desc()).limit(1)
        row = (await session.scalars(statement)).first()
    if row is None:
        raise NotFound(f"Snapshot {snapshot_id!r} was not found.")
    return row


async def list_snapshots(
    session: AsyncSession,
    *,
    gym_id: str | None = None,
    source: str | None = None,
    q: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> Page[Snapshot]:
    statement = select(Snapshot)
    if gym_id:
        statement = statement.where(Snapshot.gym_id == gym_id)
    if source:
        statement = statement.where(Snapshot.source == source)
    if q:
        like = f"%{q.strip().lower()}%"
        statement = statement.where(or_(func.lower(Snapshot.label).like(like), Snapshot.snapshot_hash.like(like), Snapshot.run_id.like(like)))
    return await paginate(session, statement.order_by(Snapshot.created_at.desc(), Snapshot.id.desc()), page, page_size)


def serialize(platform: PlatformContext, row: Snapshot) -> dict[str, Any]:
    return {
        "id": row.id,
        "snapshot_hash": row.snapshot_hash,
        "gym_id": row.gym_id,
        "gym_version": row.gym_version,
        "label": row.label,
        "source": row.source,
        "run_id": row.run_id,
        "size_bytes": row.size_bytes,
        "available": platform.envs.store.exists(row.snapshot_hash),
        "created_at": row.created_at,
    }


async def record(
    session: AsyncSession,
    *,
    snapshot_hash: str,
    gym_id: str | None,
    gym_version: str | None,
    label: str,
    source: str,
    run_id: str | None = None,
    size_bytes: int | None = None,
    actor: User | None = None,
    unique: bool = False,
) -> Snapshot:
    """Add a snapshot row. With ``unique`` an existing row for the same hash and source is reused."""
    if unique:
        statement = select(Snapshot).where(Snapshot.snapshot_hash == snapshot_hash, Snapshot.source == source).limit(1)
        existing = (await session.scalars(statement)).first()
        if existing is not None:
            return existing
    row = Snapshot(
        snapshot_hash=snapshot_hash,
        gym_id=gym_id,
        gym_version=gym_version,
        label=label.strip()[:200],
        source=source,
        run_id=run_id,
        size_bytes=size_bytes,
        created_by=actor.id if actor else None,
    )
    session.add(row)
    await session.flush()
    return row


def _label(label: str | None, default: str) -> str:
    return (label or "").strip()[:200] or default


# --------------------------------------------------------------------------- create
async def snapshot_instance(platform: PlatformContext, session: AsyncSession, actor: User | None, instance_id: str, label: str | None = None) -> Snapshot:
    """Snapshot the current state of an environment instance (works for run instances too: it only reads)."""
    instance = await instances.get_row(session, instance_id)
    ref = await instances.instance_snapshot(platform, session, instance_id)
    return await record(
        session,
        snapshot_hash=ref["snapshot_hash"],
        gym_id=instance.gym_id,
        gym_version=instance.gym_version,
        label=_label(label, f"State of {instance.label or instance.id}"),
        source="instance",
        run_id=instance.run_id,
        size_bytes=ref.get("size_bytes"),
        actor=actor,
    )


async def snapshot_template(
    platform: PlatformContext, session: AsyncSession, actor: User | None, gym_id: str, version: str | None = None, label: str | None = None
) -> Snapshot:
    """Snapshot a gym's seed state (its template)."""
    package = await explorable_package(platform, session, gym_id, version)

    def work() -> Any:
        return platform.envs.store.put_sqlite(platform.envs.template_path(package), gym_id=package.id, gym_version=package.version)

    ref = await asyncio.to_thread(work)
    return await record(
        session,
        snapshot_hash=ref.snapshot_hash,
        gym_id=package.id,
        gym_version=package.version,
        label=_label(label, f"{package.manifest.name} {package.version} — seed"),
        source="gym_template",
        size_bytes=ref.size_bytes,
        actor=actor,
        unique=label is None,
    )


async def snapshot_database(
    platform: PlatformContext, session: AsyncSession, actor: User | None, database_id: str, *, gym_id: str | None = None, label: str | None = None
) -> Snapshot:
    """Snapshot a registered SQLite database so that it can be used as an initial state."""
    database = await databases.get_database(session, database_id)
    path = databases.file_path(platform, database)
    gym_id = gym_id or database.gym_id
    version = None
    if gym_id:
        package = await explorable_package(platform, session, gym_id, None)
        version = package.version
    ref = await asyncio.to_thread(platform.envs.store.put_sqlite, path, gym_id=gym_id, gym_version=version)
    database.content_hash = ref.snapshot_hash
    return await record(
        session,
        snapshot_hash=ref.snapshot_hash,
        gym_id=gym_id,
        gym_version=version,
        label=_label(label, f"Database {database.name}"),
        source="database",
        size_bytes=ref.size_bytes,
        actor=actor,
    )


# --------------------------------------------------------------------------- restore / delete
async def restore_snapshot(
    platform: PlatformContext, session: AsyncSession, actor: User | None, snapshot_id: str, *, label: str | None = None, instance_id: str | None = None
) -> dict[str, Any]:
    """Restore a snapshot into an environment instance.

    Templates and run databases are immutable, so "restore" means: reset an existing explorer instance to
    the snapshot, or create a new explorer instance from it.
    """
    row = await get_snapshot(session, snapshot_id)
    if not platform.envs.store.exists(row.snapshot_hash):
        raise Conflict("The data of this snapshot is no longer stored.")
    if not row.gym_id:
        raise Invalid("This snapshot is not associated with a gym, so no environment can be created from it. Associate its database with a gym first.")
    initial_state = {"type": "snapshot", "snapshot_id": row.snapshot_hash}
    if instance_id:
        instance = await instances.get_row(session, instance_id)
        if instance.gym_id != row.gym_id:
            raise Invalid(f"Instance {instance_id} runs gym {instance.gym_id!r}; the snapshot belongs to {row.gym_id!r}.")
        result = await instances.reset_instance(platform, session, instance_id, initial_state=initial_state)
        return {"instance": instances.serialize(instance), **result}
    return await instances.create_instance(
        platform,
        session,
        actor,
        gym_id=row.gym_id,
        version=row.gym_version,
        label=_label(label, f"Restored: {row.label or row.snapshot_hash[:12]}"),
        kind="explorer",
        initial_state=initial_state,
    )


async def references(session: AsyncSession, row: Snapshot) -> dict[str, Any]:
    """What still points at this snapshot's data."""
    task_ids = [
        task.id
        for task in (await session.scalars(select(Task).where(Task.archived.is_(False)))).all()
        if (task.definition.get("initial_state") or {}).get("snapshot_id") in (row.id, row.snapshot_hash)
    ]
    other_rows = int(
        await session.scalar(select(func.count()).select_from(Snapshot).where(Snapshot.snapshot_hash == row.snapshot_hash, Snapshot.id != row.id)) or 0
    )
    runs = int(
        await session.scalar(
            select(func.count()).select_from(Run).where(or_(Run.initial_state_hash == row.snapshot_hash, Run.final_state_hash == row.snapshot_hash))
        )
        or 0
    )
    return {"task_ids": task_ids, "other_snapshot_rows": other_rows, "runs": runs}


async def delete_snapshot(platform: PlatformContext, session: AsyncSession, snapshot_id: str) -> dict[str, Any]:
    """Delete a snapshot row; the blob goes too unless another snapshot, a task or a run still needs it."""
    row = await get_snapshot(session, snapshot_id)
    refs = await references(session, row)
    if refs["task_ids"]:
        raise Conflict(
            f"This snapshot is the initial state of {len(refs['task_ids'])} task(s). Change or archive those tasks first.",
            details={"task_ids": refs["task_ids"][:20]},
        )
    blob_removed = False
    if not refs["other_snapshot_rows"] and not refs["runs"]:
        blob_removed = await asyncio.to_thread(platform.envs.store.delete, row.snapshot_hash)
    await session.delete(row)
    await session.flush()
    return {"id": row.id, "snapshot_hash": row.snapshot_hash, "blob_removed": blob_removed, "kept_because": refs if not blob_removed else None}


# --------------------------------------------------------------------------- inspect / compare
def _open(platform: PlatformContext, snapshot_hash: str) -> DbHandle:
    if not platform.envs.store.exists(snapshot_hash):
        raise NotFound("The data of this snapshot is no longer stored.")
    return platform.envs.store.open(snapshot_hash)


async def with_snapshot(platform: PlatformContext, snapshot_hash: str, work: Any) -> Any:
    def run() -> Any:
        handle = _open(platform, snapshot_hash)
        try:
            return work(handle)
        finally:
            handle.close()

    return await asyncio.to_thread(run)


async def compare(platform: PlatformContext, session: AsyncSession, a: str, b: str, *, max_rows: int = 500) -> dict[str, Any]:
    """Row-level diff from snapshot ``a`` to snapshot ``b`` (ids or hashes)."""
    first, second = await get_snapshot(session, a), await get_snapshot(session, b)

    def work() -> dict[str, Any]:
        left = _open(platform, first.snapshot_hash)
        try:
            right = _open(platform, second.snapshot_hash)
            try:
                left_tables = {table["name"] for table in browse.schema(left.db, with_counts=False)["tables"]}
                right_tables = {table["name"] for table in browse.schema(right.db, with_counts=False)["tables"]}
                diff = compute_diff(left.db, right.db, max_rows=max_rows)
            finally:
                right.close()
        finally:
            left.close()
        return {
            "diff": diff.model_dump(mode="json"),
            "tables_only_in_a": sorted(left_tables - right_tables),
            "tables_only_in_b": sorted(right_tables - left_tables),
        }

    result = await asyncio.to_thread(work)
    return {"a": serialize(platform, first), "b": serialize(platform, second), "identical": first.snapshot_hash == second.snapshot_hash, **result}


async def compare_hashes(platform: PlatformContext, initial_hash: str, final_hash: str, *, max_rows: int | None = 500) -> dict[str, Any]:
    """Full state diff between two stored states (used for a run's on-demand diff, spec §5)."""

    def work() -> dict[str, Any]:
        left = _open(platform, initial_hash)
        try:
            right = _open(platform, final_hash)
            try:
                return compute_diff(left.db, right.db, max_rows=max_rows).model_dump(mode="json")
            finally:
                right.close()
        finally:
            left.close()

    return await asyncio.to_thread(work)


# --------------------------------------------------------------------------- gym templates
async def reset_template(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str | None = None) -> dict[str, Any]:
    """Rebuild a gym's template database from its schema and seed (spec §19).

    Running instances are unaffected: every instance is a private copy made at reset time.
    """
    package = await explorable_package(platform, session, gym_id, version)
    if not package.trusted:
        if platform.sandbox is None:
            raise Conflict("Uploaded gyms are built in the sandbox, and no sandbox runner is configured.")
        path = await platform.sandbox.build_template(platform.envs, package, force=True)
    else:
        path = await asyncio.to_thread(platform.envs.rebuild_template, package)

    def facts() -> dict[str, Any]:
        from rlgym_envruntime import open_sqlite

        opened = open_sqlite(path, read_only=True)
        try:
            schema = browse.schema(opened.db)
        finally:
            opened.close()
        return {"tables": len(schema["tables"]), "rows": sum(table["row_count"] or 0 for table in schema["tables"]), "size_bytes": path.stat().st_size}

    return {"gym_id": package.id, "version": package.version, **(await asyncio.to_thread(facts))}


def template_handle(platform: PlatformContext, gym_id: str, version: str | None = None) -> DbHandle:
    """Read-only handle on a gym's template. Blocking."""
    from rlgym_envruntime import open_sqlite

    package = resolve_package(platform, gym_id, version)
    return open_sqlite(platform.envs.template_path(package), read_only=True)
