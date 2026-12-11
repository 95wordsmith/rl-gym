"""Oracle validation of tasks (spec §10), executed by workers."""

from __future__ import annotations

import logging
from typing import Any

from rlgym_agent import validate_task as run_oracle_checks
from rlgym_core import ValidationCheck, ValidationReport
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import utcnow
from ..errors import DomainError
from ..jobs import job
from ..models import Task
from . import service

logger = logging.getLogger("rlgym.platform.tasks")


async def request_validation(session: AsyncSession, task_id: str) -> Task:
    """Mark the task as awaiting validation. Enqueue the job after the transaction has committed."""
    row = await service.get_task(session, task_id)
    row.validation_report = {"pending": True, "requested_at": utcnow().isoformat()}
    await session.flush()
    return row


#: Bulk validation (start-up, gym activation) is spread out: one job every few seconds, so a run that is
#: started meanwhile is picked up immediately instead of waiting behind dozens of validation jobs.
BULK_VALIDATION_SPACING_SECONDS = 2.0


async def enqueue_validation(platform: PlatformContext, task_id: str, *, defer_seconds: float = 0.0) -> None:
    await platform.queue.enqueue("validate_task", task_id, defer_seconds=defer_seconds)


def _failed(message: str, definition_hash: str | None = None) -> ValidationReport:
    return ValidationReport(
        valid=False,
        definition_hash=definition_hash,
        checks=[ValidationCheck(id="setup", label="Task can be loaded and its gym is available", status="error", detail=message)],
    )


@job("validate_task")
async def validate_task_job(platform: PlatformContext, task_id: str) -> dict[str, Any] | None:
    definition = None
    definition_hash: str | None = None
    package_hash: str | None = None
    error: str | None = None
    async with platform.session() as session:
        row = await session.get(Task, task_id)
        if row is None:
            return None
        try:
            stored = service.definition_of(row)
            definition_hash = stored.definition_hash()
            definition, package = await service.pin_definition(platform, session, stored)
            resolved, _ = await service.resolve_initial_state(platform, session, definition.initial_state, package)
            definition.initial_state = resolved
            package_hash = package.package_hash
        except DomainError as exc:
            error = exc.message
        except Exception as exc:  # noqa: BLE001 - a broken definition must produce a report, not a dead job
            error = f"{type(exc).__name__}: {exc}"

    if error is not None or definition is None:
        report = _failed(error or "The task could not be loaded.", definition_hash)
    else:
        try:
            report = await run_oracle_checks(definition, platform.envs, python_runner=platform.python_runner)
        except Exception as exc:  # noqa: BLE001
            logger.exception("validation of task %s crashed", task_id)
            report = _failed(f"Validation could not run: {type(exc).__name__}: {exc}", definition_hash)

    requeue = False
    async with platform.session() as session:
        row = await session.get(Task, task_id)
        if row is None:
            return None
        current_hash: str | None = None
        try:
            current_hash = service.definition_of(row).definition_hash()
        except Exception:  # noqa: BLE001
            pass
        if definition_hash is not None and current_hash != definition_hash:
            # The task was edited while the job ran: only a report for the current definition counts.
            row.validation_report = {"pending": True, "requested_at": utcnow().isoformat()}
            requeue = True
        else:
            row.validation_report = report.model_dump(mode="json")
            row.validation_status = "validated" if report.valid else "invalid"
            row.validated_definition_hash = definition_hash
            row.validated_package_hash = package_hash
            row.validated_at = utcnow()
    if requeue:
        await enqueue_validation(platform, task_id)
        return None
    return report.model_dump(mode="json")


async def stale_task_ids(platform: PlatformContext, session: AsyncSession, *, gym_id: str | None = None) -> list[str]:
    """Tasks with an oracle solution whose validation is missing or no longer matches the task / gym version."""
    statement = select(Task).where(Task.archived.is_(False))
    if gym_id:
        statement = statement.where(Task.gym_id == gym_id)
    stale = []
    for row in (await session.scalars(statement)).all():
        if not row.definition.get("oracle_solution"):
            continue
        status, is_stale = service.effective_validation(platform, row)
        never_validated = status == "draft" and (row.validation_report is None or row.validation_report.get("pending"))
        if is_stale or never_validated:
            stale.append(row.id)
    return stale


async def revalidate_stale(platform: PlatformContext, *, gym_id: str | None = None) -> list[str]:
    """Queue validation for every task that needs it (start-up, gym activation) — spec §10, last paragraph."""
    async with platform.session() as session:
        task_ids = await stale_task_ids(platform, session, gym_id=gym_id)
        for task_id in task_ids:
            await request_validation(session, task_id)
    for index, task_id in enumerate(task_ids):
        await enqueue_validation(platform, task_id, defer_seconds=index * BULK_VALIDATION_SPACING_SECONDS)
    return task_ids
