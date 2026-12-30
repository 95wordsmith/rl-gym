"""Oracle validation of tasks (spec §10), executed by workers."""

from __future__ import annotations

import asyncio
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
    row.validation_report = _pending(row)
    await session.flush()
    return row


def _pending(row: Task) -> dict[str, Any]:
    """The placeholder shown while a validation is queued. It keeps what the last proof was made on."""
    report: dict[str, Any] = {"pending": True, "requested_at": utcnow().isoformat()}
    recorded = service.validated_on(row.validation_report)
    if recorded is not None:
        report["validated_on"] = recorded
    return report


#: How many oracle validations compute at the same time in one process (see ``validation_slots``).
VALIDATION_CONCURRENCY = 1


def validation_slots(platform: PlatformContext) -> asyncio.Semaphore:
    """Validations take turns.

    A validation replays the task several times on private copies of the gym's database: CPU work in threads.
    Several at once do not finish sooner, they get in each other's way - eight validations of a 20 MB gym took
    358 s together and about 100 s one after another.
    """
    slots = platform.extras.get("validation_slots")
    if slots is None:
        slots = platform.extras["validation_slots"] = asyncio.Semaphore(VALIDATION_CONCURRENCY)
    return slots


async def enqueue_validation(platform: PlatformContext, task_id: str, *, defer_seconds: float = 0.0) -> None:
    await platform.queue.enqueue("validate_task", task_id, defer_seconds=defer_seconds)


async def enqueue_bulk_validation(platform: PlatformContext, task_ids: list[str]) -> None:
    """Validate many tasks (start-up, gym activation, a new default database) in **one** job, one after another.

    One job occupies one worker slot, however many tasks it covers: a run that is started meanwhile is picked up
    at once instead of waiting behind dozens of validation jobs.
    """
    if task_ids:
        await platform.queue.enqueue("validate_tasks", list(task_ids))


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
    package = None
    started_from: str | None = None
    start_known = False  # whether ``started_from`` was worked out (it is None for starts pinned by content)
    error: str | None = None
    async with platform.session() as session:
        row = await session.get(Task, task_id)
        if row is None:
            return None
        try:
            stored = service.definition_of(row)
            definition_hash = stored.definition_hash()
            definition, package = await service.pin_definition(platform, session, stored)
            started_from = service.seed_identity(platform, package, definition.initial_state)
            start_known = True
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
            async with validation_slots(platform):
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
        moved = False
        try:
            current = service.definition_of(row)
            current_hash = current.definition_hash()
            # The gym's default database may have been changed while the oracle was replayed on the old one.
            moved = start_known and package is not None and service.seed_identity(platform, package, current.initial_state) != started_from
        except Exception:  # noqa: BLE001
            pass
        if (definition_hash is not None and current_hash != definition_hash) or moved:
            # The task was edited, or its starting database replaced, while the job ran: only a report
            # for the task as it is now counts.
            row.validation_report = _pending(row)
            requeue = True
        else:
            stored_report = report.model_dump(mode="json")
            if start_known:
                # The seed database the verdict was reached on (see service.effective_validation).
                stored_report["validated_on"] = {"seed": started_from}
            row.validation_report = stored_report
            row.validation_status = "validated" if report.valid else "invalid"
            row.validated_definition_hash = definition_hash
            row.validated_package_hash = package_hash
            row.validated_at = utcnow()
    if requeue:
        await enqueue_validation(platform, task_id)
        return None
    return report.model_dump(mode="json")


@job("validate_tasks")
async def validate_tasks_job(platform: PlatformContext, task_ids: list[str]) -> dict[str, Any]:
    """Bulk validation: the tasks that are still waiting, one after another (see ``enqueue_bulk_validation``)."""
    validated = skipped = 0
    for task_id in task_ids:
        async with platform.session() as session:
            row = await session.get(Task, task_id)
            waiting = row is not None and bool((row.validation_report or {}).get("pending"))
        if not waiting:  # deleted, edited, or validated on request since it was queued
            skipped += 1
            continue
        try:
            await validate_task_job(platform, task_id)
            validated += 1
        except Exception:  # noqa: BLE001 - one task must not keep the others from being validated
            logger.exception("validation of task %s failed", task_id)
    return {"validated": validated, "skipped": skipped}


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
        # A finished validation always ends as "validated" or "invalid", so a draft has no verdict that counts:
        # it was never validated, its validation was interrupted, or its definition was replaced since (an
        # installation upgraded by an earlier version can hold such drafts together with their old report).
        if is_stale or status == "draft":
            stale.append(row.id)
        elif status == "validated" and not (row.validation_report or {}).get("golden_run"):
            # Validated by a version that did not keep what the tools returned: replay once more, so that the
            # proof can be read. The verdict stays in force meanwhile.
            stale.append(row.id)
    return stale


async def revalidate_stale(platform: PlatformContext, *, gym_id: str | None = None) -> list[str]:
    """Queue validation for every task that needs it (start-up, gym activation) — spec §10, last paragraph."""
    async with platform.session() as session:
        task_ids = await stale_task_ids(platform, session, gym_id=gym_id)
        for task_id in task_ids:
            await request_validation(session, task_id)
    await enqueue_bulk_validation(platform, task_ids)
    return task_ids
