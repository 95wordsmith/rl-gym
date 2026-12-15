"""Synchronise the gym registry on disk with the platform database (built-in gyms, their oracle tasks)."""

from __future__ import annotations

import logging
from typing import Any

from rlgym_core import TaskDefinition
from rlgym_envruntime import GymPackage, GymPackageError, version_key
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import utcnow
from ..models import Gym, GymVersion, Task

logger = logging.getLogger("rlgym.platform.gyms")


async def upsert_gym_version(
    session: AsyncSession, package: GymPackage, *, source: str, status: str, created_by: str | None = None, info: dict[str, Any] | None = None
) -> tuple[Gym, GymVersion, bool]:
    """Create or refresh the rows for ``package``. Returns ``(gym, version, changed)``."""
    manifest = package.manifest
    gym = await session.get(Gym, package.id)
    if gym is None:
        gym = Gym(id=package.id, name=manifest.name, domain=manifest.domain, description=manifest.description, source=source, created_by=created_by)
        session.add(gym)
    row = await session.scalar(select(GymVersion).where(GymVersion.gym_id == package.id, GymVersion.version == package.version))
    manifest_json = manifest.model_dump(mode="json", by_alias=True)
    changed = False
    if row is None:
        row = GymVersion(
            gym_id=package.id,
            version=package.version,
            status=status,
            trusted=package.trusted,
            package_hash=package.package_hash,
            manifest_hash=package.manifest_hash,
            manifest=manifest_json,
            tool_count=len(package.registry),
            info=info or {},
            created_by=created_by,
            activated_at=utcnow() if status == "active" else None,
        )
        session.add(row)
        changed = True
    elif row.package_hash != package.package_hash:
        row.package_hash = package.package_hash
        row.manifest_hash = package.manifest_hash
        row.manifest = manifest_json
        row.tool_count = len(package.registry)
        row.trusted = package.trusted
        changed = True
    await session.flush()
    return gym, row, changed


async def register_package_tasks(session: AsyncSession, package: GymPackage, *, source: str = "builtin") -> list[str]:
    """Upsert the package's oracle tasks as platform tasks. Returns ids whose definition changed."""
    try:
        tasks: list[TaskDefinition] = package.oracle_tasks()
    except GymPackageError as exc:
        logger.error("oracle tasks of %s are invalid: %s", package.ref, exc)
        return []
    changed: list[str] = []
    for task in tasks:
        assert task.id is not None
        definition = task.model_dump(mode="json", exclude={"validation_status"})
        row = await session.get(Task, task.id)
        if row is None:
            row = Task(id=task.id, source=source, gym_id=package.id, gym_version=package.version, definition=definition, name=task.name)
            session.add(row)
            changed.append(task.id)
        elif row.definition != definition:
            # A newer package - or a newer version of this program, whose task model has more fields - replaces
            # the stored definition. The old report is about the old definition: drop it, so that start-up
            # validates the task again (validation.stale_task_ids) instead of leaving it a draft for good.
            row.definition = definition
            row.validation_status = "draft"
            row.validation_report = None
            changed.append(task.id)
        row.name = task.name
        row.description = task.description
        row.category = task.category
        row.difficulty = task.difficulty
        row.tags = list(task.tags)
        row.benchmark = task.benchmark
        row.gym_id = package.id
        row.gym_version = package.version
        row.archived = False
    await session.flush()
    return changed


async def sync_builtin_gyms(platform: PlatformContext) -> dict[str, Any]:
    """Register every built-in gym and its oracle tasks. Idempotent; called at start-up and by ``make seed``."""
    platform.registry.refresh()
    summary: dict[str, Any] = {"gyms": [], "tasks_changed": [], "load_errors": dict(platform.registry.load_errors)}
    latest: dict[str, GymPackage] = {}
    for package in platform.registry.list():
        if package.trusted and (package.id not in latest or version_key(package.version) > version_key(latest[package.id].version)):
            latest[package.id] = package
    async with platform.session() as session:
        for package in platform.registry.list():
            if not package.trusted:
                continue
            gym, row, _ = await upsert_gym_version(session, package, source="builtin", status="active")
            row.status = "active"
            row.trusted = True
            if latest[package.id] is package:
                gym.name = package.manifest.name
                gym.domain = package.manifest.domain
                gym.description = package.manifest.description
                gym.active_version = package.version
                gym.source = "builtin"
                summary["tasks_changed"] += await register_package_tasks(session, package)
                summary["gyms"].append(package.ref)
    return summary
