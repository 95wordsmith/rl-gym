"""Start-up on an installation that already holds data - what happens when the program is upgraded in place."""

from __future__ import annotations

import asyncio

from platform_fixtures import EASY_TASK, MEDIUM_TASK, drain
from rlgym_platform.bootstrap import bootstrap
from rlgym_platform.models import Task
from rlgym_platform.task_mgmt import validation
from sqlalchemy import select


async def _task(platform, task_id: str = EASY_TASK) -> Task:
    async with platform.session() as session:
        row = await session.get(Task, task_id)
        assert row is not None
        return row


async def test_restarting_an_unchanged_installation_changes_and_validates_nothing(platform):
    before = await _task(platform)
    summary = await bootstrap(platform)
    assert summary["gyms"]["load_errors"] == {} and summary["gyms"]["tasks_changed"] == [] and summary["revalidating"] == []
    after = await _task(platform)
    assert after.validation_status == "validated" and after.validated_at == before.validated_at


async def test_a_task_stored_by_an_older_version_is_replaced_and_validated_again(platform):
    """A newer version writes task definitions with fields the older one did not have: the stored ones differ."""
    async with platform.session() as session:
        row = await session.get(Task, EASY_TASK)
        validated_before = row.validated_at
        older = dict(row.definition)
        older.pop("initial_state")
        row.definition = older
    assert (await _task(platform)).validation_status == "validated"

    summary = await bootstrap(platform)
    assert summary["gyms"]["tasks_changed"] == [EASY_TASK] and summary["revalidating"] == [EASY_TASK]
    waiting = await _task(platform)
    assert waiting.validation_status == "draft" and "initial_state" in waiting.definition
    await drain(platform)
    done = await _task(platform)
    assert done.validation_status == "validated" and done.validated_at > validated_before
    assert done.validation_report["valid"] is True and not done.validation_report.get("pending")
    # Nothing is left to do at the next start.
    assert (await bootstrap(platform))["revalidating"] == []


async def test_drafts_that_an_earlier_upgrade_left_with_their_old_report_are_validated(platform):
    """The state the first in-place upgrade produced: reset to draft, but the finished report of the old definition kept."""
    async with platform.session() as session:
        row = await session.get(Task, EASY_TASK)
        validated_before = row.validated_at
        assert row.validation_report and not row.validation_report.get("pending")
        row.validation_status = "draft"

    summary = await bootstrap(platform)
    assert summary["gyms"]["tasks_changed"] == [] and summary["revalidating"] == [EASY_TASK]
    await drain(platform)
    done = await _task(platform)
    assert done.validation_status == "validated" and done.validated_at > validated_before


async def test_bulk_validation_is_one_job_that_validates_one_task_at_a_time(platform, monkeypatch):
    """Many validations at once are slower than one after another, and must not occupy every worker slot."""
    real_checks, real_enqueue = validation.run_oracle_checks, platform.queue.enqueue
    running = most = 0
    queued: list[str] = []

    async def watched_checks(*args, **kwargs):
        nonlocal running, most
        running += 1
        most = max(most, running)
        try:
            await asyncio.sleep(0.05)  # room for another validation to start alongside, if it could
            return await real_checks(*args, **kwargs)
        finally:
            running -= 1

    async def watched_enqueue(name, *args, **kwargs):
        queued.append(name)
        return await real_enqueue(name, *args, **kwargs)

    monkeypatch.setattr(validation, "run_oracle_checks", watched_checks)
    monkeypatch.setattr(platform.queue, "enqueue", watched_enqueue)
    async with platform.session() as session:
        for row in (await session.scalars(select(Task))).all():
            row.validation_status = "draft"

    summary = await bootstrap(platform)
    assert len(summary["revalidating"]) == 10 and queued == ["validate_tasks"]
    # A validation asked for on its own meanwhile takes its turn instead of running alongside ...
    async with platform.session() as session:
        await validation.request_validation(session, MEDIUM_TASK)
    await validation.enqueue_validation(platform, MEDIUM_TASK)
    await drain(platform, timeout=300)

    assert most == 1 and queued == ["validate_tasks", "validate_task"]
    async with platform.session() as session:
        rows = (await session.scalars(select(Task))).all()
        assert len(rows) == 10 and all(row.validation_status == "validated" and not row.validation_report.get("pending") for row in rows)


async def test_bulk_validation_skips_tasks_that_no_longer_wait(platform, monkeypatch):
    calls: list[str] = []
    real_checks = validation.run_oracle_checks

    async def counting(definition, *args, **kwargs):
        calls.append(definition.id)
        return await real_checks(definition, *args, **kwargs)

    monkeypatch.setattr(validation, "run_oracle_checks", counting)
    async with platform.session() as session:
        await validation.request_validation(session, EASY_TASK)
    # MEDIUM_TASK is validated and not waiting; a task that does not exist is passed over as well.
    result = await validation.validate_tasks_job(platform, [EASY_TASK, MEDIUM_TASK, "no.such.task"])
    assert result == {"validated": 1, "skipped": 2} and calls == [EASY_TASK]
