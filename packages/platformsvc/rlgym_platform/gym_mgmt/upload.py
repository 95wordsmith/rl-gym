"""Gym registration (spec §18): upload → tool registration → database → validation → activation.

Uploaded packages are untrusted. This module only handles them as *data* (archive checks, manifest and
JSON-schema parsing, files on disk); every step that executes package code goes through the sandbox.
"""

from __future__ import annotations

import asyncio
import json
import shutil
import uuid
from pathlib import Path
from typing import Any

from rlgym_envruntime import GymPackage, GymPackageError
from rlgym_envruntime.sqlite_backend import copy_database, integrity_problems
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import utcnow
from ..db_mgmt import browse
from ..db_mgmt import service as databases
from ..errors import Conflict, Invalid, NotFound, Unavailable
from ..models import Gym, GymVersion, Run, Task, User
from ..security import ArchiveLimits, UploadRejected, safe_extract
from . import service
from .sync import register_package_tasks, upsert_gym_version

#: Manifest fields the registration form (wizard step 1) may set; they replace the values in ``gym.json``.
OVERRIDABLE = ("name", "description", "domain", "version", "author", "license")
EDITABLE_STATUSES = ("uploaded", "validated", "invalid")


def archive_limits(platform: PlatformContext) -> ArchiveLimits:
    settings = platform.settings
    return ArchiveLimits(max_entries=settings.max_package_entries, max_unpacked_bytes=settings.max_package_unpacked_mb * 1024 * 1024)


def _apply_overrides(root: Path, overrides: dict[str, Any]) -> None:
    """Rewrite ``gym.json`` (and the two documentation files) with the values typed into the wizard."""
    manifest_path = root / "gym.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise GymPackageError(f"gym.json is missing or not valid JSON: {exc}") from exc
    if not isinstance(manifest, dict):
        raise GymPackageError("gym.json must contain a JSON object")
    changed = False
    for key in OVERRIDABLE:
        value = overrides.get(key)
        if isinstance(value, str) and value.strip() and manifest.get(key) != value.strip():
            manifest[key] = value.strip()
            changed = True
    if changed:
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    for key, default in (("documentation", manifest.get("docs") or "README.md"), ("instructions", (manifest.get("environment") or {}).get("instructions"))):
        text = overrides.get(key)
        if isinstance(text, str) and text.strip() and isinstance(default, str) and default:
            target = (root / default).resolve()
            if target.is_relative_to(root.resolve()):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")


def _static_problems(package: GymPackage) -> list[str]:
    problems = []
    if package.manifest.runtime.dependencies:
        allowed = {"pydantic", "sqlalchemy", "jsonschema"}
        extra = [dep for dep in package.manifest.runtime.dependencies if dep.split(">")[0].split("=")[0].split("<")[0].split("~")[0].split("[")[0].strip().lower() not in allowed]
        if extra:
            problems.append(
                "runtime.dependencies lists packages that are not available in the sandbox image (it has no network): "
                + ", ".join(extra)
                + ". Gym code may use the Python standard library and the rlgym SDK."
            )
    if package.manifest.database.engine != "sqlite":
        problems.append("Only SQLite-backed gym packages can be uploaded in this version (database.engine must be \"sqlite\").")
    return problems


async def register_upload(
    platform: PlatformContext, session: AsyncSession, actor: User | None, data: bytes, *, overrides: dict[str, Any] | None = None, filename: str = ""
) -> dict[str, Any]:
    """Wizard step 2: harden and unpack the archive, parse the manifest and tool schemas, record the version."""
    staging = platform.settings.uploads_dir / f"gym-{uuid.uuid4().hex}"

    def unpack() -> GymPackage:
        safe_extract(data, staging, archive_limits(platform))
        if overrides:
            _apply_overrides(staging, overrides)
        return GymPackage.load(staging, trusted=False)

    try:
        staged = await asyncio.to_thread(unpack)
    except UploadRejected as exc:
        await asyncio.to_thread(shutil.rmtree, staging, True)
        raise Invalid("The package was rejected: " + "; ".join(exc.problems[:5]), details={"problems": exc.problems}) from exc
    except GymPackageError as exc:
        await asyncio.to_thread(shutil.rmtree, staging, True)
        raise Invalid("The package is not a valid gym: " + "; ".join(exc.problems[:5]), details={"problems": exc.problems}) from exc

    try:
        problems = _static_problems(staged)
        if problems:
            raise Invalid("; ".join(problems), details={"problems": problems})
        gym = await session.get(Gym, staged.id)
        if gym is not None and gym.source == "builtin":
            raise Conflict(f"{staged.id!r} is the id of a built-in gym. Choose another id in gym.json.")
        existing = await session.scalar(select(GymVersion).where(GymVersion.gym_id == staged.id, GymVersion.version == staged.version))
        if existing is not None and existing.status not in EDITABLE_STATUSES:
            raise Conflict(
                f"Gym {staged.id}@{staged.version} is already {existing.status}. Versions are immutable once activated — "
                "bump the version in gym.json to register a new one."
            )
        final = platform.settings.installed_gyms_dir / staged.id / staged.version / "package"

        def install() -> None:
            if final.parent.exists():
                shutil.rmtree(final.parent)
            final.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(staging), str(final))
            platform.envs.package_template_dest(staged).unlink(missing_ok=True)

        await asyncio.to_thread(install)
    except Exception:
        await asyncio.to_thread(shutil.rmtree, staging, True)
        raise

    platform.registry.refresh()
    package = service.resolve_package(platform, staged.id, staged.version)
    gym, row, _ = await upsert_gym_version(
        session, package, source="upload", status="uploaded", created_by=actor.id if actor else None, info={"filename": filename[:200], "size_bytes": len(data)}
    )
    row.status = "uploaded"
    row.trusted = False
    row.validation_report = None
    row.info = {**(row.info or {}), "filename": filename[:200], "size_bytes": len(data), "uploaded_at": utcnow().isoformat(), "database": {"source": "package_seed"}}
    if gym.active_version is None:
        gym.name, gym.domain, gym.description = package.manifest.name, package.manifest.domain, package.manifest.description
    await session.flush()
    return {"gym_id": package.id, "version": package.version, "package_hash": package.package_hash, "tools": len(package.registry)}


# --------------------------------------------------------------------------- step 3: tools
async def tool_registration(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str) -> dict[str, Any]:
    """Auto-discovered tools with their implementation status (found / missing / failing)."""
    row = await service.get_version_row(session, gym_id, version)
    package = service.resolve_package(platform, gym_id, version)
    tools = service.list_tools(package)
    discovery: dict[str, Any] = {"available": False, "reason": None, "import_error": None}
    implemented: set[str] | None = None
    if package.trusted:
        try:
            implemented = set(await asyncio.to_thread(package.load_implementations))
            discovery["available"] = True
        except Exception as exc:  # noqa: BLE001
            discovery["import_error"] = f"{type(exc).__name__}: {exc}"
            implemented = set()
            discovery["available"] = True
    elif platform.sandbox is None:
        discovery["reason"] = "No sandbox is configured, so the implementations of an uploaded gym cannot be inspected."
    else:
        try:
            found = await platform.sandbox.discover(package)
            implemented = set(found.get("implemented") or [])
            discovery.update(available=True, import_error=found.get("import_error"), has_init_hook=found.get("has_init_hook"))
        except Exception as exc:  # noqa: BLE001 - shown to the user; the wizard stays usable
            discovery["reason"] = f"The sandbox could not inspect the package: {getattr(exc, 'message', None) or exc}"
    failing: dict[str, list[dict[str, Any]]] = {}
    for case in (row.validation_report or {}).get("tool_case_results") or []:
        if not case.get("passed"):
            failing.setdefault(str(case.get("tool")), []).append({"id": case.get("id"), "problems": case.get("problems")})
    for tool in tools:
        if implemented is None:
            tool["implementation"] = "unknown"
        elif tool["name"] not in implemented:
            tool["implementation"] = "missing"
        elif tool["name"] in failing:
            tool["implementation"] = "failing"
        else:
            tool["implementation"] = "found"
        tool["failing_cases"] = failing.get(tool["name"], [])
    return {"gym_id": gym_id, "version": version, "status": row.status, "discovery": discovery, "tools": tools}


# --------------------------------------------------------------------------- step 4: database
async def database_options(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str) -> dict[str, Any]:
    row = await service.get_version_row(session, gym_id, version)
    package = service.resolve_package(platform, gym_id, version)
    facts = await service.template_facts(platform, package)
    manifest = package.manifest.database
    return {
        "gym_id": gym_id,
        "version": version,
        "status": row.status,
        "engine": manifest.engine,
        "required_tables": manifest.required_tables,
        "current": (row.info or {}).get("database") or {"source": "package_seed"},
        "package_seed": {"schema": manifest.schema_file, "seed": manifest.seed, "migrations": manifest.migrations},
        "template": facts,
        "editable": row.status in EDITABLE_STATUSES,
    }


async def check_database(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str, database_id: str) -> dict[str, Any]:
    """Schema compatibility of a registered database with the gym (required tables and expected columns)."""
    package = service.resolve_package(platform, gym_id, version)
    database = await databases.get_database(session, database_id)
    schema = await databases.with_handle(platform, database, lambda handle: browse.schema(handle.db))
    report = databases.compatibility(package, schema)
    facts = await service.template_facts(platform, package)
    if facts.get("available"):
        report["column_gaps"] = databases.column_gaps(facts["schema"], schema)
        template_tables = {table["name"] for table in facts["schema"]["tables"]}
        report["missing_template_tables"] = sorted(template_tables - {table["name"] for table in schema["tables"]})
        report["compatible"] = report["compatible"] and not report["column_gaps"] and not report["missing_template_tables"]
    else:
        report["column_gaps"] = None
        report["missing_template_tables"] = None
        report["note"] = "Column-level expectations are known once the package's own database has been built (run validation first)."
    report["usable_as_template"] = database.kind in databases.SQLITE_KINDS
    if not report["usable_as_template"]:
        report["note"] = (
            "External PostgreSQL databases can be inspected and queried, but episodes run on per-run SQLite copies. "
            "Export the data as a SQL dump or SQLite file to use it as this gym's database."
        )
    report["database"] = databases.serialize(database)
    report["schema"] = schema
    return report


async def use_database(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str, database_id: str | None) -> dict[str, Any]:
    """Make a registered SQLite database this version's template, or go back to the package's own seed.

    Allowed until the version is activated. The version must be validated again afterwards.
    """
    row = await service.get_version_row(session, gym_id, version)
    if row.status not in EDITABLE_STATUSES:
        raise Conflict(f"Gym {gym_id}@{version} is {row.status}; its database can no longer be changed.")
    package = service.resolve_package(platform, gym_id, version)
    dest = platform.envs.package_template_dest(package)
    if database_id is None:
        await asyncio.to_thread(dest.unlink, True)
        choice: dict[str, Any] = {"source": "package_seed"}
    else:
        report = await check_database(platform, session, gym_id, version, database_id)
        if not report["usable_as_template"]:
            raise Invalid(report["note"])
        if report["missing_tables"]:
            raise Invalid("The database is missing required tables: " + ", ".join(report["missing_tables"]), details={"report": {k: v for k, v in report.items() if k != "schema"}})
        database = await databases.get_database(session, database_id)
        source = databases.file_path(platform, database)

        def install() -> None:
            problems = [problem for problem in integrity_problems(source) if problem.startswith(("integrity", "not a readable"))]
            if problems:
                raise Invalid("The database failed integrity checks: " + "; ".join(problems[:3]))
            dest.unlink(missing_ok=True)
            copy_database(source, dest)

        await asyncio.to_thread(install)
        database.gym_id = gym_id
        choice = {"source": "database", "database_id": database.id, "database_name": database.name}
    row.info = {**(row.info or {}), "database": choice}
    row.status = "uploaded"
    row.validation_report = None
    await session.flush()
    return {"gym_id": gym_id, "version": version, "database": choice, "status": row.status}


# --------------------------------------------------------------------------- step 5: activation and lifecycle
async def activate(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str) -> GymVersion:
    """Activate a validated version (admin only, enforced by the API). Activated versions are immutable."""
    gym = await service.get_gym_row(session, gym_id)
    row = await service.get_version_row(session, gym_id, version)
    if row.status == "active":
        raise Conflict(f"Gym {gym_id}@{version} is already active.")
    if row.status not in ("validated", "archived"):
        raise Conflict(f"Gym {gym_id}@{version} cannot be activated: its status is {row.status}. All required validation checks must pass first.")
    package = service.resolve_package(platform, gym_id, version)
    if row.status == "validated" and row.package_hash != package.package_hash:
        raise Conflict("The package on disk no longer matches the validated package. Upload and validate it again.")
    row.status = "active"
    row.activated_at = row.activated_at or utcnow()
    gym.active_version = version
    gym.name, gym.domain, gym.description = package.manifest.name, package.manifest.domain, package.manifest.description
    await register_package_tasks(session, package, source="builtin")
    await session.flush()
    return row


async def archive(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str) -> GymVersion:
    """Retire a version: existing runs keep pointing at it, but it is no longer the default for new tasks."""
    gym = await service.get_gym_row(session, gym_id)
    row = await service.get_version_row(session, gym_id, version)
    if row.status != "active":
        raise Conflict(f"Only active versions can be archived (status: {row.status}).")
    if gym.source == "builtin":
        raise Conflict("Built-in gyms cannot be archived.")
    row.status = "archived"
    if gym.active_version == version:
        statement = select(GymVersion).where(GymVersion.gym_id == gym_id, GymVersion.status == "active", GymVersion.version != version).order_by(GymVersion.activated_at.desc())
        replacement = (await session.scalars(statement)).first()
        gym.active_version = replacement.version if replacement else None
    await session.flush()
    return row


async def delete_version(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str) -> None:
    """Remove a version that was never activated (its package directory and template go with it)."""
    gym = await service.get_gym_row(session, gym_id)
    row = await service.get_version_row(session, gym_id, version)
    if row.status not in EDITABLE_STATUSES:
        raise Conflict(f"Gym {gym_id}@{version} is {row.status}. Activated versions are immutable and cannot be deleted; archive it instead.")
    used = await session.scalar(select(func.count()).select_from(Run).where(Run.gym_id == gym_id, Run.gym_version == version))
    if used:
        raise Conflict("Runs reference this version.")
    try:
        package = service.resolve_package(platform, gym_id, version)
        await asyncio.to_thread(platform.envs.package_template_dest(package).unlink, True)
    except NotFound:
        pass
    directory = platform.settings.installed_gyms_dir / gym_id / version
    await asyncio.to_thread(shutil.rmtree, directory, True)
    await session.delete(row)
    await session.flush()
    remaining = await session.scalar(select(func.count()).select_from(GymVersion).where(GymVersion.gym_id == gym_id))
    has_tasks = await session.scalar(select(func.count()).select_from(Task).where(Task.gym_id == gym_id))
    if not remaining and not has_tasks:
        await session.delete(gym)
    platform.registry.refresh()


def require_sandbox(platform: PlatformContext) -> Any:
    if platform.sandbox is None:
        raise Unavailable(
            "No sandbox is configured. Uploaded gym code only ever runs inside the sandbox, so this action is not available "
            "(set RLGYM_SANDBOX_RUNNER_URL, or RLGYM_SANDBOX_LOCAL_DOCKER=true for local development)."
        )
    return platform.sandbox
