"""Validation of gym versions (spec §18 step 5), executed by workers.

Built-in gyms are validated in the worker process. Uploaded gyms are validated inside one sandbox
container, which also produces their template database.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any

from rlgym_agent import validate_gym
from rlgym_core import GymValidationReport, ValidationCheck
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import utcnow
from ..errors import Conflict
from ..jobs import job
from ..models import GymVersion
from . import service

logger = logging.getLogger("rlgym.platform.gyms")

#: A version that has been "validating" for longer than this may be validated again.
STALE_VALIDATION_SECONDS = 20 * 60


async def request_validation(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str) -> GymVersion:
    """Mark the version as validating. The caller enqueues ``validate_gym_version`` after committing."""
    row = await service.get_version_row(session, gym_id, version)
    if row.status in ("active", "archived"):
        raise Conflict(f"Gym {gym_id}@{version} is {row.status}; activated versions are immutable.")
    info = dict(row.info or {})
    previous = row.status
    if row.status == "validating":
        # A worker that died mid-validation must not block the version forever.
        try:
            age = (utcnow() - datetime.fromisoformat(str(info.get("validation_requested_at")))).total_seconds()
        except ValueError:
            age = STALE_VALIDATION_SECONDS
        if age < STALE_VALIDATION_SECONDS:
            raise Conflict("Validation is already running for this version.")
        previous = str(info.get("previous_status") or "uploaded")
    service.resolve_package(platform, gym_id, version)
    row.status = "validating"
    row.info = {**info, "validation_requested_at": utcnow().isoformat(), "previous_status": previous}
    await session.flush()
    return row


def _failed(check_id: str, label: str, detail: str, package: Any | None = None) -> GymValidationReport:
    return GymValidationReport(
        valid=False,
        gym_id=package.id if package else None,
        version=package.version if package else None,
        package_hash=package.package_hash if package else None,
        checks=[ValidationCheck(id=check_id, label=label, status="error", detail=detail)],
    )


async def _validate(platform: PlatformContext, gym_id: str, version: str, custom_database: bool) -> GymValidationReport:
    try:
        package = service.resolve_package(platform, gym_id, version)
    except Exception as exc:  # noqa: BLE001
        return _failed("manifest", "Package can be loaded", getattr(exc, "message", None) or str(exc))
    if package.trusted:
        return await validate_gym(package, platform.envs, python_runner=platform.python_runner)
    if platform.sandbox is None:
        return _failed(
            "sandbox",
            "Sandbox is available",
            "No sandbox is configured. Uploaded gym code only ever runs inside the sandbox, so this package cannot be validated.",
            package,
        )
    template = None
    if custom_database:
        dest = platform.envs.package_template_dest(package)
        if not dest.is_file():
            return _failed("database", "Database is available", "The database selected for this gym is missing; choose it again.", package)
        template = await asyncio.to_thread(dest.read_bytes)
    try:
        result = await platform.sandbox.validate_package(package, template=template)
    except Exception as exc:  # noqa: BLE001 - sandbox failures become a visible check, not a dead job
        logger.warning("sandbox validation of %s failed: %s", package.ref, exc)
        return _failed("sandbox", "Validation ran inside the sandbox", getattr(exc, "message", None) or f"{type(exc).__name__}: {exc}", package)
    try:
        report = GymValidationReport.model_validate(result["report"])
    except Exception as exc:  # noqa: BLE001
        return _failed("sandbox", "Validation ran inside the sandbox", f"The sandbox returned an unreadable report: {type(exc).__name__}", package)
    # Never trust identity fields coming out of the container.
    report.gym_id, report.version, report.package_hash = package.id, package.version, package.package_hash
    if report.valid:
        if result.get("template") is None:
            report.valid = False
            report.checks.append(ValidationCheck(id="template", label="Template database was produced", status="error", detail="The sandbox returned no template database."))
        else:
            try:
                await platform.sandbox.build_template(platform.envs, package, force=True, data=result["template"])
            except Exception as exc:  # noqa: BLE001
                report.valid = False
                detail = "; ".join(getattr(exc, "problems", None) or [str(exc)])
                report.checks.append(ValidationCheck(id="template", label="Template database passes integrity checks", status="fail", detail=detail))
    return report


@job("validate_gym_version")
async def validate_gym_version(platform: PlatformContext, gym_id: str, version: str) -> dict[str, Any] | None:
    async with platform.session() as session:
        row = await service.get_version_row(session, gym_id, version)
        if row.status != "validating":
            return None
        expected_hash = row.package_hash
        custom_database = ((row.info or {}).get("database") or {}).get("source") == "database"
    try:
        report = await _validate(platform, gym_id, version, custom_database)
    except Exception as exc:  # noqa: BLE001 - the version must never stay "validating"
        logger.exception("validation of %s@%s crashed", gym_id, version)
        report = _failed("internal", "Validation could run", f"{type(exc).__name__}: {exc}")
    async with platform.session() as session:
        row = await service.get_version_row(session, gym_id, version)
        if row.status != "validating" or row.package_hash != expected_hash:
            return None
        row.validation_report = report.model_dump(mode="json")
        row.status = "validated" if report.valid else "invalid"
        row.info = {**(row.info or {}), "validated_at": utcnow().isoformat(), "stats": report.stats}
    logger.info("gym validation finished", extra={"gym": f"{gym_id}@{version}", "valid": report.valid})
    return {"gym_id": gym_id, "version": version, "valid": report.valid}
