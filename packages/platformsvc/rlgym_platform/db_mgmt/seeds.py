"""Seed databases of a gym on the platform (spec §19): list, inspect, upload, choose a default, delete, reset.

A gym has one schema and any number of *seed databases* - named starting states. The ones a package
ships are fixed; more can be added at any time by uploading a ``.sql`` script of ``INSERT`` statements
or a SQLite file. An upload is accepted only when it fits the gym's schema: every row loads, every
foreign key holds and a user to act as can be found (:meth:`rlgym_envruntime.SeedCatalog.add`).

Every seed is built once into an immutable *template* database; episodes always run on private copies
of a template. "Resetting a database" therefore means rebuilding its template from the seed file, which
never touches running episodes.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from rlgym_core import ActingPrincipal, ensure_utc, parse_iso, to_iso
from rlgym_envruntime import (
    DbHandle,
    EpisodeConfigError,
    GymPackage,
    GymPackageError,
    SeedNotFound,
    SeedRejected,
    SeedSource,
    UntrustedPackageError,
    context_values,
    describe_schema,
    open_sqlite,
    principal_summary,
    read_seed_info,
    template_file,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..errors import Conflict, Invalid, NotFound
from ..gym_mgmt.service import explorable_package
from ..models import Task, User

#: What an uploaded seed may be. The content decides (a SQLite header or SQL text), not the file name.
ACCEPTED_FORMATS = (".sql", ".sqlite", ".sqlite3", ".db")


def get_seed(platform: PlatformContext, package: GymPackage, seed_id: str | None) -> SeedSource:
    """One seed database of ``package`` (``None`` = the gym's current default)."""
    try:
        return platform.envs.seeds.get(package, seed_id)
    except SeedNotFound:
        raise NotFound(f"Gym {package.id!r} has no seed database {seed_id!r}.") from None


def _problems(exc: BaseException) -> list[str]:
    found = getattr(exc, "problems", None)
    return [str(item) for item in found][:20] if found else [str(exc)]


def template_path(platform: PlatformContext, package: GymPackage, seed: SeedSource) -> Path:
    """Template of one seed, built on first use. Raises ``Conflict`` with the reason when it cannot be."""
    try:
        return platform.envs.template_path(package, seed.id)
    except UntrustedPackageError:
        raise Conflict("The database of an uploaded gym is built during validation in the sandbox. Validate the gym version first.") from None
    except (GymPackageError, EpisodeConfigError, OSError) as exc:
        raise Conflict(
            f"Seed database {seed.id!r} could not be built for {package.ref}.", details={"problems": _problems(exc)}
        ) from exc


def seed_handle(platform: PlatformContext, package: GymPackage, seed_id: str | None = None) -> DbHandle:
    """Read-only handle on the template of one seed database. Blocking."""
    return open_sqlite(template_path(platform, package, get_seed(platform, package, seed_id)), read_only=True)


def _facts(platform: PlatformContext, package: GymPackage, seed: SeedSource, *, with_schema: bool = False) -> dict[str, Any]:
    """Row counts, size, start time and acting user of one seed's template. Blocking; never raises."""
    try:
        path = template_path(platform, package, seed)
    except Conflict as exc:
        return {"available": False, "reason": exc.message, "problems": (exc.details or {}).get("problems", [])}
    handle = open_sqlite(path, read_only=True)
    try:
        schema = describe_schema(handle.db, with_counts=True)
        info = read_seed_info(handle.db)
        try:
            acting = platform.envs.principal_of(handle.db, package)
            principal: dict[str, Any] = {**principal_summary(acting), "context": context_values(package, acting.record)}
        except EpisodeConfigError as exc:
            principal = {"error": str(exc)}
        facts: dict[str, Any] = {
            "available": True,
            "table_count": len(schema.tables),
            "total_rows": sum(table.row_count or 0 for table in schema.tables),
            "size_bytes": path.stat().st_size,
            "principal": principal,
            "initial_time": info.get("initial_time") or to_iso(package.manifest.environment.initial_time),
            "built_at": to_iso(datetime.fromtimestamp(path.stat().st_mtime).astimezone()),
        }
        if with_schema:
            facts["schema"] = schema.model_dump()
        return facts
    finally:
        handle.close()


def serialize(platform: PlatformContext, package: GymPackage, seed: SeedSource, *, with_schema: bool = False) -> dict[str, Any]:
    """Everything the UI shows about one seed database. Blocking (it may build the template)."""
    return {
        **seed.summary(),
        "fingerprint": seed.fingerprint or None,
        "deletable": seed.origin == "uploaded",
        "template": _facts(platform, package, seed, with_schema=with_schema),
    }


async def task_usage(session: AsyncSession, gym_id: str) -> dict[str, list[str]]:
    """``seed id → ids of the (not archived) tasks that start from it``."""
    usage: dict[str, list[str]] = {}
    rows = (await session.scalars(select(Task).where(Task.gym_id == gym_id, Task.archived.is_(False)))).all()
    for task in rows:
        initial = (task.definition or {}).get("initial_state") or {}
        if initial.get("type") == "seed_database" and initial.get("seed_id"):
            usage.setdefault(str(initial["seed_id"]), []).append(task.id)
    return usage


async def list_seeds(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str | None = None) -> dict[str, Any]:
    package = await explorable_package(platform, session, gym_id, version)
    usage = await task_usage(session, package.id)

    def work() -> list[dict[str, Any]]:
        return [serialize(platform, package, seed) for seed in platform.envs.seeds.list(package)]

    items = await asyncio.to_thread(work)
    for item in items:
        item["task_count"] = len(usage.get(item["id"], []))
    return {
        "gym_id": package.id,
        "version": package.version,
        "default_seed_id": next((item["id"] for item in items if item["default"]), None),
        "package_default_seed_id": package.manifest.database.default_seed().id,
        "accepted_formats": list(ACCEPTED_FORMATS),
        "items": items,
    }


async def seed_detail(platform: PlatformContext, session: AsyncSession, gym_id: str, seed_id: str, version: str | None = None) -> dict[str, Any]:
    package = await explorable_package(platform, session, gym_id, version)
    seed = get_seed(platform, package, seed_id)
    usage = await task_usage(session, package.id)
    data = await asyncio.to_thread(serialize, platform, package, seed, with_schema=True)
    return {"gym_id": package.id, "version": package.version, **data, "task_ids": usage.get(seed.id, [])}


# --------------------------------------------------------------------------- upload
def _moment(value: str | None) -> datetime | None:
    if value is None or not str(value).strip():
        return None
    try:
        return ensure_utc(parse_iso(str(value).strip()))
    except (ValueError, TypeError):
        raise Invalid("initial_time must be an ISO 8601 date and time, for example 2026-03-01T09:00:00Z.", details={"field": "initial_time"}) from None


def _principal(user_ref: str | None, role: str | None) -> ActingPrincipal | None:
    if not (user_ref or "").strip():
        if (role or "").strip():
            raise Invalid("acting_role needs acting_user_ref (the user the role belongs to).", details={"field": "acting_user_ref"})
        return None
    try:
        return ActingPrincipal(user_ref=user_ref.strip(), role=(role or "").strip() or None)
    except ValidationError:
        raise Invalid("acting_user_ref must look like <table>:<primary key>, for example users:12.", details={"field": "acting_user_ref"}) from None


def _plain(problems: list[str]) -> list[str]:
    """Problems of a rejected upload without the runtime's generic headline (the caller has its own)."""
    specific = [problem for problem in problems if "does not fit the gym's schema" not in problem]
    return specific or list(problems)


def _reject(exc: SeedRejected) -> Invalid:
    problems = _plain(exc.problems)
    return Invalid(
        "This file does not fit the gym's database: " + "; ".join(problems[:3]) + (f" (+{len(problems) - 3} more)" if len(problems) > 3 else ""),
        details={"problems": problems[:50], "notes": exc.notes[:50]},
    )


async def check_upload(
    platform: PlatformContext,
    session: AsyncSession,
    gym_id: str,
    version: str | None,
    *,
    uploaded: Path,
    initial_time: str | None = None,
    acting_user_ref: str | None = None,
    acting_role: str | None = None,
    max_bytes: int | None = None,
) -> dict[str, Any]:
    """Dry run of an upload: does this file fit the gym's schema? Nothing is stored."""
    from rlgym_envruntime import check_seed
    from rlgym_envruntime.seeds import sniff_kind
    from rlgym_envruntime.sqlite_backend import file_fingerprint

    package = await explorable_package(platform, session, gym_id, version)
    moment, principal = _moment(initial_time), _principal(acting_user_ref, acting_role)

    def work() -> dict[str, Any]:
        candidate = SeedSource(
            id="candidate", name="candidate", kind=sniff_kind(uploaded), path=uploaded, origin="uploaded",
            initial_time=moment, acting_principal=principal, fingerprint=file_fingerprint(uploaded),
        )
        result = check_seed(package, candidate, max_bytes=max_bytes, work_dir=platform.settings.uploads_dir).to_dict()
        result["problems"] = _plain(result["problems"])
        return result

    return {"gym_id": package.id, "version": package.version, **(await asyncio.to_thread(work))}


async def upload_seed(
    platform: PlatformContext,
    session: AsyncSession,
    actor: User | None,
    gym_id: str,
    version: str | None,
    *,
    uploaded: Path,
    filename: str = "",
    seed_id: str | None = None,
    name: str = "",
    description: str = "",
    initial_time: str | None = None,
    acting_user_ref: str | None = None,
    acting_role: str | None = None,
    max_bytes: int | None = None,
) -> dict[str, Any]:
    """Add a seed database to a gym from an uploaded ``.sql`` script or SQLite file.

    The file is loaded into a throwaway copy of the gym's schema first; it is stored only when every
    row fits. Uploaded SQL may contain data statements for the gym's own tables and nothing else.
    """
    package = await explorable_package(platform, session, gym_id, version)
    moment, principal = _moment(initial_time), _principal(acting_user_ref, acting_role)
    label = name.strip() or Path(filename).stem

    def work() -> dict[str, Any]:
        try:
            seed, check = platform.envs.seeds.add(
                package,
                uploaded,
                seed_id=(seed_id or "").strip() or None,
                name=label,
                description=description,
                initial_time=moment,
                acting_principal=principal,
                created_by=actor.id if actor else None,
                max_bytes=max_bytes,
                source={"file_name": filename} if filename else None,
            )
        except SeedRejected as exc:
            raise _reject(exc) from exc
        return {**serialize(platform, package, seed), "check": check.to_dict()}

    data = await asyncio.to_thread(work)
    return {"gym_id": package.id, "version": package.version, **data, "task_count": 0}


# --------------------------------------------------------------------------- default / delete
async def set_default(platform: PlatformContext, session: AsyncSession, gym_id: str, seed_id: str | None) -> dict[str, Any]:
    """Choose the seed database that ``gym_default`` means from now on (``None`` = the package's own)."""
    package = await explorable_package(platform, session, gym_id, None)
    if seed_id is not None:
        seed = get_seed(platform, package, seed_id)
        await asyncio.to_thread(template_path, platform, package, seed)  # a default that cannot be built helps nobody

    def work() -> SeedSource:
        return platform.envs.seeds.set_default(package, seed_id)

    chosen = await asyncio.to_thread(work)
    return {"gym_id": package.id, "default_seed_id": chosen.id, "package_default_seed_id": package.manifest.database.default_seed().id}


async def delete_seed(platform: PlatformContext, session: AsyncSession, gym_id: str, seed_id: str) -> dict[str, Any]:
    """Remove an uploaded seed database (the ones a package ships belong to the package)."""
    package = await explorable_package(platform, session, gym_id, None)
    seed = get_seed(platform, package, seed_id)
    if seed.origin != "uploaded":
        raise Conflict(f"Seed database {seed_id!r} is shipped with the gym package and cannot be deleted.")
    used = (await task_usage(session, package.id)).get(seed.id, [])
    if used:
        raise Conflict(
            f"{len(used)} task(s) start from this seed database. Change or archive those tasks first.", details={"task_ids": used[:20]}
        )

    def work() -> None:
        for version in platform.registry.versions(package.id):
            other = platform.registry.get(package.id, version)
            template_file(platform.envs.templates_dir, other, seed).unlink(missing_ok=True)
        try:
            platform.envs.seeds.remove(package, seed.id)
        except SeedRejected as exc:
            raise Conflict("; ".join(exc.problems)) from exc

    await asyncio.to_thread(work)
    return {"gym_id": package.id, "seed_id": seed.id, "deleted": True, "was_default": seed.default}


# --------------------------------------------------------------------------- reset
async def reset(
    platform: PlatformContext,
    session: AsyncSession,
    gym_id: str,
    version: str | None = None,
    *,
    seed_id: str | None = None,
    all_seeds: bool = False,
) -> dict[str, Any]:
    """Rebuild seed database templates from their seed files: one seed, or every seed of the gym.

    Running instances are unaffected: every instance is a private copy made at reset time.
    """
    package = await explorable_package(platform, session, gym_id, version)
    seeds = platform.envs.seeds.list(package) if all_seeds else [get_seed(platform, package, seed_id)]
    results: list[dict[str, Any]] = []
    for seed in seeds:
        entry: dict[str, Any] = {"seed_id": seed.id, "name": seed.name, "default": seed.default}
        try:
            if platform.envs.needs_sandbox_build(package, seed):
                if platform.sandbox is None:
                    raise Conflict("Uploaded gyms are built in the sandbox, and no sandbox runner is configured.")
                if seed.id != package.manifest.database.default_seed().id:
                    raise Conflict("A Python seed generator of an uploaded gym is only supported as the gym's default seed.")
                await platform.sandbox.build_template(platform.envs, package, force=True)
            else:
                await asyncio.to_thread(platform.envs.rebuild_template, package, seed.id)
        except Conflict as exc:
            entry["error"] = exc.message
        except (GymPackageError, EpisodeConfigError, UntrustedPackageError, OSError) as exc:
            entry["error"] = "; ".join(_problems(exc)[:3])
        else:
            facts = await asyncio.to_thread(_facts, platform, package, seed)
            entry.update(tables=facts.get("table_count"), rows=facts.get("total_rows"), size_bytes=facts.get("size_bytes"))
            if not facts.get("available"):
                entry["error"] = facts.get("reason")
        results.append(entry)
    failed = [entry for entry in results if "error" in entry]
    if failed and len(results) == 1:
        raise Conflict(f"Seed database {failed[0]['seed_id']!r} could not be rebuilt: {failed[0]['error']}")
    first = next((entry for entry in results if entry["default"]), results[0])
    return {
        "gym_id": package.id,
        "version": package.version,
        "seed_id": first["seed_id"],
        "tables": first.get("tables"),
        "rows": first.get("rows"),
        "size_bytes": first.get("size_bytes"),
        "seeds": results,
        "failed": len(failed),
    }
