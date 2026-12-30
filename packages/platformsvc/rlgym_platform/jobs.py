"""Background job queue (D-05).

Arq (Redis) in every deployment. The ``inline`` backend runs jobs as tasks of the current process; it exists
for the hermetic test-suite and is refused unless ``RLGYM_ENV=test`` or ``RLGYM_ALLOW_INLINE_QUEUE=true``.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from .context import PlatformContext

logger = logging.getLogger("rlgym.platform.jobs")

JobHandler = Callable[..., Awaitable[Any]]
#: name → ``async handler(platform, *args)``. Filled by the service modules via ``@job``.
JOB_HANDLERS: dict[str, JobHandler] = {}


def job(name: str) -> Callable[[JobHandler], JobHandler]:
    def register(handler: JobHandler) -> JobHandler:
        JOB_HANDLERS[name] = handler
        return handler

    return register


def load_job_handlers() -> dict[str, JobHandler]:
    """Import every module that registers jobs and return the registry."""
    from .chat_mgmt import execute as chat_execute  # noqa: F401
    from .db_mgmt import maintenance  # noqa: F401
    from .gym_mgmt import validation as gym_validation  # noqa: F401
    from .review_mgmt import execute as review_execute  # noqa: F401
    from .rollouts import execute as batch_execute  # noqa: F401
    from .run_mgmt import execute as run_execute  # noqa: F401
    from .sft_mgmt import drafting as sft_drafting  # noqa: F401
    from .sft_mgmt import model_review as sft_model_review  # noqa: F401
    from .task_mgmt import validation as task_validation  # noqa: F401

    return JOB_HANDLERS


class JobQueue(Protocol):
    backend: str

    async def enqueue(self, name: str, *args: Any, job_id: str | None = None, defer_seconds: float = 0.0) -> str | None:
        """Queue a job. ``defer_seconds`` delays bulk background work so it cannot starve interactive jobs."""
        ...

    async def close(self) -> None: ...


class ArqQueue:
    backend = "arq"

    def __init__(self, pool: Any) -> None:
        self._pool = pool

    @classmethod
    async def connect(cls, redis_url: str) -> ArqQueue:
        from arq import create_pool
        from arq.connections import RedisSettings

        return cls(await create_pool(RedisSettings.from_dsn(redis_url)))

    async def enqueue(self, name: str, *args: Any, job_id: str | None = None, defer_seconds: float = 0.0) -> str | None:
        queued = await self._pool.enqueue_job(name, *args, _job_id=job_id, _defer_by=defer_seconds if defer_seconds > 0 else None)
        return queued.job_id if queued is not None else job_id

    async def close(self) -> None:
        await self._pool.aclose()


class InlineQueue:
    """Runs jobs in this process. Testing / no-Redis development only."""

    backend = "inline"

    def __init__(self, platform: PlatformContext | None = None, *, concurrency: int = 4) -> None:
        self.platform = platform
        self._tasks: set[asyncio.Task[Any]] = set()
        self._semaphore = asyncio.Semaphore(concurrency)
        self.failures: list[tuple[str, BaseException]] = []

    async def _run(self, name: str, args: tuple[Any, ...]) -> None:
        handlers = load_job_handlers()
        async with self._semaphore:
            try:
                await handlers[name](self.platform, *args)
            except Exception as exc:  # noqa: BLE001 - mirror a worker: log, never crash the host process
                logger.exception("inline job %s%r failed", name, args)
                self.failures.append((name, exc))

    async def enqueue(self, name: str, *args: Any, job_id: str | None = None, defer_seconds: float = 0.0) -> str | None:
        # ``defer_seconds`` is ignored: there is no other work to make room for in a test process.
        if name not in load_job_handlers():
            raise KeyError(f"unknown job {name!r}")
        task = asyncio.create_task(self._run(name, args), name=f"job:{name}")
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return job_id

    async def join(self, timeout: float | None = 120.0) -> None:
        """Wait until every queued job (including jobs enqueued by jobs) has finished."""

        async def drain() -> None:
            while self._tasks:
                await asyncio.gather(*list(self._tasks), return_exceptions=True)

        await asyncio.wait_for(drain(), timeout)

    async def close(self) -> None:
        for task in list(self._tasks):
            task.cancel()
        if self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)
