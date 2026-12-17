"""Arq worker: executes runs, batches, validations and maintenance jobs in separate processes (spec §2).

The API only enqueues work; nothing long-running executes inside a request. Start with::

    python -m rlgym_worker            # or: arq rlgym_worker.main.WorkerSettings

Concurrency: ``RLGYM_WORKER_CONCURRENCY`` (default 4) is the number of runs one worker process executes at the
same time. Single runs and the runs of a batch share that limit (see ``run_mgmt.execute.run_slots``), so the
Arq job limit below is only an upper bound on jobs that are *held* by this process.
"""

from __future__ import annotations

import logging
from typing import Any

from arq import cron
from arq.connections import RedisSettings
from arq.worker import func
from rlgym_platform.bootstrap import schema_state
from rlgym_platform.chat_mgmt.execute import reap_stale_chats
from rlgym_platform.config import get_settings
from rlgym_platform.context import PlatformContext
from rlgym_platform.db_mgmt import maintenance
from rlgym_platform.jobs import load_job_handlers
from rlgym_platform.logging_setup import configure_logging
from rlgym_platform.review_mgmt.execute import reap_stale_reviews

logger = logging.getLogger("rlgym.worker")

#: Read by ``GET /api/system/status`` to tell whether a worker is alive. Keep in sync with the API.
WORKER_HEALTH_KEY = "rlgym:worker:health"
HEALTH_CHECK_INTERVAL_SECONDS = 15

#: Per-job time limits (seconds). Runs carry their own wall-clock limit; these are the outer safety net.
SHORT_JOB_TIMEOUT = 30 * 60
JOB_TIMEOUTS = {"validate_task": SHORT_JOB_TIMEOUT, "validate_gym_version": 60 * 60, "cleanup_expired": SHORT_JOB_TIMEOUT}


def _wrap(name: str, handler: Any) -> Any:
    async def run(ctx: dict[str, Any], *args: Any) -> Any:
        return await handler(ctx["platform"], *args)

    run.__name__ = run.__qualname__ = name
    return run


def build_functions(run_timeout: int, batch_timeout: int) -> list[Any]:
    functions = []
    for name, handler in sorted(load_job_handlers().items()):
        timeout = JOB_TIMEOUTS.get(name, batch_timeout if name == "execute_batch" else run_timeout)
        # max_tries=1: a job is never retried automatically. A run that died with its worker is closed by
        # ``reap_stale_runs`` and can be re-run from the UI; silently running it twice would duplicate results.
        functions.append(func(_wrap(name, handler), name=name, timeout=timeout, max_tries=1, keep_result=3600))
    return functions


async def startup(ctx: dict[str, Any]) -> None:
    settings = get_settings()
    configure_logging(settings.log_level, json_logs=settings.log_json)
    platform = await PlatformContext.create(settings)
    state = await schema_state(platform)
    if state["missing"]:
        await platform.close()
        raise RuntimeError(
            "The platform database has not been migrated (missing tables: " + ", ".join(state["missing"][:5]) + "). "
            "Run `python -m rlgym_platform.cli migrate` (the `migrate` service in docker compose) first."
        )
    ctx["platform"] = platform
    reaped = await maintenance.reap_stale_runs(platform)
    await reap_stale_chats(platform)
    await reap_stale_reviews(platform)
    logger.info(
        "worker started",
        extra={"concurrency": settings.worker_concurrency, "sandbox": platform.sandbox is not None, "stale_runs_closed": len(reaped)},
    )


async def shutdown(ctx: dict[str, Any]) -> None:
    platform: PlatformContext | None = ctx.get("platform")
    if platform is not None:
        await platform.close()
    logger.info("worker stopped")


async def reap_stale_runs(ctx: dict[str, Any]) -> int:
    reaped = await maintenance.reap_stale_runs(ctx["platform"])
    if reaped:
        logger.warning("closed %d run(s) whose worker stopped responding", len(reaped), extra={"run_ids": reaped[:20]})
    chats = await reap_stale_chats(ctx["platform"])
    if chats:
        logger.warning("freed %d chat session(s) whose worker stopped responding", len(chats), extra={"chat_ids": chats[:20]})
    reviews = await reap_stale_reviews(ctx["platform"])
    if reviews:
        logger.warning("closed %d review(s) whose worker stopped responding", len(reviews), extra={"review_ids": reviews[:20]})
    return len(reaped) + len(chats) + len(reviews)


async def nightly_cleanup(ctx: dict[str, Any]) -> dict[str, Any]:
    """Retention clean-up (spec §5): run databases, snapshots and artifacts older than the retention window."""
    return await maintenance.cleanup_job(ctx["platform"])


def _worker_settings() -> type:
    settings = get_settings()

    class _Settings:
        functions = build_functions(settings.run_job_timeout_seconds, settings.run_job_timeout_seconds * 4)
        cron_jobs = [
            cron(reap_stale_runs, minute=set(range(0, 60, 2)), run_at_startup=False),
            cron(nightly_cleanup, hour=3, minute=17, run_at_startup=False),
        ]
        on_startup = startup
        on_shutdown = shutdown
        redis_settings = RedisSettings.from_dsn(settings.redis_url)
        # Runs wait for a run slot inside their job; the extra slots keep validations and batch
        # orchestration moving while every run slot is busy.
        max_jobs = settings.worker_concurrency + 8
        job_timeout = settings.run_job_timeout_seconds
        max_tries = 1
        keep_result = 3600
        health_check_key = WORKER_HEALTH_KEY
        health_check_interval = HEALTH_CHECK_INTERVAL_SECONDS
        # Give running episodes time to record a clean stop when the worker is asked to shut down.
        job_completion_wait = 20
        handle_signals = True

    return _Settings


WorkerSettings = _worker_settings()
