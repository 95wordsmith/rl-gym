"""Gym catalogue: list, detail, documentation, schema, tools."""

from __future__ import annotations

import asyncio
from typing import Any

from rlgym_core import SchemaInfo, to_iso
from rlgym_envruntime import (
    DatabaseSource,
    EpisodeConfigError,
    GymNotFound,
    GymPackage,
    GymPackageError,
    SeedNotFound,
    UntrustedPackageError,
    describe_schema,
    open_sqlite,
    principal_summary,
    read_seed_info,
    resolve_principal,
    tool_samples,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..errors import Conflict, NotFound
from ..models import Gym, GymVersion, Task
from . import system_messages

#: Version states in which a gym may be explored (Tool Explorer, wizard test-runs).
EXPLORABLE = ("active", "validated", "invalid", "uploaded", "validating")


def resolve_package(platform: PlatformContext, gym_id: str, version: str | None = None) -> GymPackage:
    """Package from the in-memory registry; re-scans the disk once (another process may have installed it)."""
    try:
        return platform.registry.get(gym_id, version)
    except GymNotFound:
        platform.registry.refresh()
    try:
        return platform.registry.get(gym_id, version)
    except GymNotFound:
        raise NotFound(f"Gym {gym_id}@{version or 'latest'} is not registered.") from None


async def get_gym_row(session: AsyncSession, gym_id: str) -> Gym:
    gym = await session.get(Gym, gym_id)
    if gym is None:
        raise NotFound(f"Gym {gym_id!r} was not found.")
    return gym


async def get_version_row(session: AsyncSession, gym_id: str, version: str) -> GymVersion:
    row = await session.scalar(select(GymVersion).where(GymVersion.gym_id == gym_id, GymVersion.version == version))
    if row is None:
        raise NotFound(f"Gym {gym_id}@{version} was not found.")
    return row


async def runnable_package(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str | None = None) -> GymPackage:
    """The package a task or run may use: an *active* version (default: the gym's active version)."""
    gym = await get_gym_row(session, gym_id)
    version = version or gym.active_version
    if version is None:
        raise Conflict(f"Gym {gym_id!r} has no active version yet.")
    row = await get_version_row(session, gym_id, version)
    if row.status not in ("active", "archived"):
        raise Conflict(f"Gym {gym_id}@{version} is not activated (status: {row.status}).")
    return resolve_package(platform, gym_id, version)


async def explorable_package(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str | None = None) -> GymPackage:
    gym = await get_gym_row(session, gym_id)
    version = version or gym.active_version
    if version is None:
        latest = await session.scalar(
            select(GymVersion).where(GymVersion.gym_id == gym_id).order_by(GymVersion.created_at.desc()).limit(1)
        )
        if latest is None:
            raise NotFound(f"Gym {gym_id!r} has no versions.")
        version = latest.version
    await get_version_row(session, gym_id, version)
    return resolve_package(platform, gym_id, version)


# --------------------------------------------------------------------------- serialisation
def serialize_version(row: GymVersion, *, with_report: bool = False) -> dict[str, Any]:
    data = {
        "id": row.id,
        "gym_id": row.gym_id,
        "version": row.version,
        "status": row.status,
        "trusted": row.trusted,
        "package_hash": row.package_hash,
        "manifest_hash": row.manifest_hash,
        "tool_count": row.tool_count,
        "info": row.info,
        "created_at": row.created_at,
        "activated_at": row.activated_at,
        "validated": row.validation_report.get("valid") if row.validation_report else None,
    }
    if with_report:
        data["validation_report"] = row.validation_report
        data["manifest"] = row.manifest
    return data


async def list_gyms(session: AsyncSession) -> list[dict[str, Any]]:
    gyms = (await session.scalars(select(Gym).order_by(Gym.name))).all()
    versions = (await session.scalars(select(GymVersion).order_by(GymVersion.created_at))).all()
    task_counts = dict(
        (await session.execute(select(Task.gym_id, func.count()).where(Task.archived.is_(False)).group_by(Task.gym_id))).all()
    )
    by_gym: dict[str, list[GymVersion]] = {}
    for version in versions:
        by_gym.setdefault(version.gym_id, []).append(version)
    result = []
    for gym in gyms:
        rows = by_gym.get(gym.id, [])
        active = next((v for v in rows if v.version == gym.active_version), None)
        shown = active or (rows[-1] if rows else None)
        database = (shown.manifest.get("database") or {}) if shown else {}
        result.append(
            {
                "id": gym.id,
                "name": gym.name,
                "domain": gym.domain,
                "description": gym.description,
                "source": gym.source,
                "active_version": gym.active_version,
                "status": "active" if active is not None else (shown.status if shown else "empty"),
                "tool_count": shown.tool_count if shown else 0,
                "task_count": int(task_counts.get(gym.id, 0)),
                "database_engine": database.get("engine", "sqlite"),
                "versions": [serialize_version(v) for v in rows],
                "created_at": gym.created_at,
                "updated_at": gym.updated_at,
            }
        )
    return result


def serialize_tool(package: GymPackage, name: str) -> dict[str, Any]:
    tool = package.registry.get(name)
    assert tool is not None
    schema = package.registry.input_schema(name)
    properties = schema.get("properties", {}) if isinstance(schema, dict) else {}
    required = set(schema.get("required", [])) if isinstance(schema, dict) else set()
    return {
        "name": tool.name,
        "description": tool.description,
        "read_only": tool.read_only,
        "permissions": tool.permissions,
        "idempotent": tool.idempotent,
        "paginated": tool.paginated,
        "input_schema": schema,
        "output_schema": package.registry.output_schema(name),
        "parameters": [
            {
                "name": key,
                "type": spec.get("type") if isinstance(spec, dict) else None,
                "required": key in required,
                "description": spec.get("description", "") if isinstance(spec, dict) else "",
                "enum": spec.get("enum") if isinstance(spec, dict) else None,
            }
            for key, spec in properties.items()
        ],
        "examples": [example.model_dump() for example in tool.examples],
    }


def list_tools(package: GymPackage) -> list[dict[str, Any]]:
    return [serialize_tool(package, name) for name in package.registry.names()]


async def seed_tool_samples(platform: PlatformContext, package: GymPackage, tool_name: str, seed_id: str | None = None) -> dict[str, Any]:
    """Ready-made arguments for one tool with values from a seed database (nothing is called)."""

    def work() -> dict[str, Any]:
        try:
            seed = platform.envs.seeds.get(package, seed_id)
            path = platform.envs.template_path(package, seed.id)
        except SeedNotFound:
            raise NotFound(f"Gym {package.id!r} has no seed database {seed_id!r}.") from None
        except (UntrustedPackageError, GymPackageError) as exc:
            raise Conflict(f"The gym's database is not available yet: {exc}") from exc
        handle = open_sqlite(path, read_only=True)
        try:
            principal = resolve_principal(handle.db, package.manifest, seed_default=read_seed_info(handle.db).get("acting_principal"))
            return {**tool_samples(package, tool_name, DatabaseSource(handle.db, principal)), "seed_id": seed.id}
        except KeyError:
            raise NotFound(f"Gym {package.id!r} has no tool {tool_name!r}.") from None
        except EpisodeConfigError as exc:
            raise Conflict(str(exc)) from exc
        finally:
            handle.close()

    return await asyncio.to_thread(work)


def _template_facts(platform: PlatformContext, package: GymPackage, seed_id: str | None = None) -> dict[str, Any]:
    """Schema and principal read from the template of one seed database (default: the gym's default seed).

    Never runs gym code for untrusted packages.
    """
    try:
        seed = platform.envs.seeds.get(package, seed_id)
    except SeedNotFound:
        raise NotFound(f"Gym {package.id!r} has no seed database {seed_id!r}.") from None
    try:
        path = platform.envs.template_path(package, seed.id)
    except UntrustedPackageError:
        return {"available": False, "seed_id": seed.id, "reason": "The database template is built during validation in the sandbox."}
    except GymPackageError as exc:
        return {"available": False, "seed_id": seed.id, "reason": f"Seed database {seed.id!r} could not be built: {exc}"}
    handle = open_sqlite(path, read_only=True)
    try:
        schema: SchemaInfo = describe_schema(handle.db, with_counts=True)
        info = read_seed_info(handle.db)
        try:
            principal = principal_summary(resolve_principal(handle.db, package.manifest, seed_default=info.get("acting_principal")))
        except EpisodeConfigError as exc:
            principal = {"error": str(exc)}
        return {
            "available": True,
            "seed_id": seed.id,
            "seed_name": seed.name,
            "initial_time": info.get("initial_time") or to_iso(package.manifest.environment.initial_time),
            "schema": schema.model_dump(),
            "principal": principal,
            "size_bytes": path.stat().st_size,
            "total_rows": sum(table.row_count or 0 for table in schema.tables),
        }
    finally:
        handle.close()


async def template_facts(platform: PlatformContext, package: GymPackage, seed_id: str | None = None) -> dict[str, Any]:
    return await asyncio.to_thread(_template_facts, platform, package, seed_id)


def seed_summaries(platform: PlatformContext, package: GymPackage) -> list[dict[str, Any]]:
    """The gym's seed databases (package seeds and uploads) without opening any of them."""
    return [seed.summary() for seed in platform.envs.seeds.list(package)]


def _tasks_summary(package: GymPackage) -> list[dict[str, Any]]:
    try:
        tasks = package.oracle_tasks()
    except Exception:  # noqa: BLE001 - reported by validation; documentation stays available
        return []
    return [
        {"id": task.id, "name": task.name, "difficulty": task.difficulty, "category": task.category, "tags": task.tags}
        for task in tasks
    ]


async def documentation(platform: PlatformContext, package: GymPackage) -> dict[str, Any]:
    """Everything the gym documentation page shows (spec §18)."""
    manifest = package.manifest
    environment = manifest.environment
    facts = await template_facts(platform, package)
    try:
        state_machine_tools = package.tool_case_spec().get("state_machine_tools", [])
    except Exception:  # noqa: BLE001
        state_machine_tools = []
    return {
        "id": manifest.id,
        "name": manifest.name,
        "version": manifest.version,
        "description": manifest.description,
        "domain": manifest.domain,
        "author": manifest.author,
        "license": manifest.license,
        "trusted": package.trusted,
        "package_hash": package.package_hash,
        "manifest_hash": package.manifest_hash,
        "readme": package.readme,
        "instructions": package.instructions,
        "environment": {
            "initial_time": to_iso(environment.initial_time),
            "time_advance_per_step_seconds": environment.time_advance_per_step_seconds,
            "acting_principal": environment.acting_principal.model_dump(),
            "principal": facts.get("principal"),
            "roles": environment.roles,
        },
        "limits": manifest.limits.model_dump(),
        "database": {
            "engine": manifest.database.engine,
            "required_tables": manifest.database.required_tables,
            "seeds": await asyncio.to_thread(seed_summaries, platform, package),
            "template": {key: value for key, value in facts.items() if key not in ("schema", "principal")},
            "schema": facts.get("schema"),
        },
        "tools": list_tools(package),
        "state_machine_tools": state_machine_tools,
        "views": [view.model_dump() for view in package.views],
        "oracle_tasks": _tasks_summary(package),
        "manifest": manifest.model_dump(mode="json", by_alias=True),
    }


async def gym_detail(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str | None = None) -> dict[str, Any]:
    gym = await get_gym_row(session, gym_id)
    rows = (await session.scalars(select(GymVersion).where(GymVersion.gym_id == gym_id).order_by(GymVersion.created_at))).all()
    package = await explorable_package(platform, session, gym_id, version)
    docs = await documentation(platform, package)
    current = next((row for row in rows if row.version == package.version), None)
    return {
        **docs,
        "system_message": await system_messages.describe(session, package),
        "source": gym.source,
        "active_version": gym.active_version,
        "status": current.status if current else None,
        "validation_report": current.validation_report if current else None,
        "versions": [serialize_version(row) for row in rows],
    }
