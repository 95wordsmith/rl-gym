"""Process-wide wiring: settings, platform database, gym registry, environment manager, bus, queue."""

from __future__ import annotations

import logging
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, field
from typing import Any

from rlgym_envruntime import EnvManager, GymRegistry
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from .config import ConfigurationError, Settings
from .db import create_engine, create_session_factory, session_scope
from .events import EventBus, MemoryBus, RedisBus
from .jobs import ArqQueue, InlineQueue, JobQueue
from .security import RateLimiter, SecretBox

logger = logging.getLogger("rlgym.platform")


@dataclass
class PlatformContext:
    settings: Settings
    engine: AsyncEngine
    sessions: async_sessionmaker[AsyncSession]
    registry: GymRegistry
    envs: EnvManager
    bus: EventBus
    queue: JobQueue
    box: SecretBox
    secret_key: str
    limiter: RateLimiter
    redis: Any | None = None
    #: Sandbox client (uploaded gym code, Python verifiers); ``None`` when no runner is configured.
    sandbox: Any | None = None
    extras: dict[str, Any] = field(default_factory=dict)

    def session(self) -> AbstractAsyncContextManager[AsyncSession]:
        """Transactional session scope (commit on success, roll back on error)."""
        return session_scope(self.sessions)

    @property
    def python_runner(self) -> Any | None:
        return self.sandbox

    @classmethod
    async def create(cls, settings: Settings, *, connect_queue: bool = True) -> PlatformContext:
        secret_key, encryption_key = settings.resolved_secrets()
        for directory in (settings.data_dir, settings.installed_gyms_dir, settings.uploads_dir, settings.databases_dir):
            directory.mkdir(parents=True, exist_ok=True)
        if settings.uses_fallback_database:
            logger.warning("RLGYM_DATABASE_URL is not set: using the SQLite development fallback at %s", settings.data_dir / "platform.sqlite")
        engine = create_engine(settings.effective_database_url)
        sessions = create_session_factory(engine)

        redis = None
        needs_redis = settings.event_backend == "redis" or settings.queue_backend == "arq"
        if needs_redis:
            from redis.asyncio import Redis

            redis = Redis.from_url(settings.redis_url, decode_responses=True)

        bus: EventBus = RedisBus(redis) if settings.event_backend == "redis" and redis is not None else MemoryBus()

        registry = GymRegistry(settings.builtin_gyms_dir, settings.installed_gyms_dir)
        platform = cls(
            settings=settings,
            engine=engine,
            sessions=sessions,
            registry=registry,
            envs=None,  # type: ignore[arg-type] - set right below (the sandbox factory needs the context)
            bus=bus,
            queue=None,  # type: ignore[arg-type]
            box=SecretBox(encryption_key),
            secret_key=secret_key,
            limiter=RateLimiter(redis if settings.event_backend == "redis" else None),
            redis=redis,
        )

        if settings.sandbox_runner_url:
            from .sandbox_client import SandboxClient

            if not settings.sandbox_token:
                raise ConfigurationError("RLGYM_SANDBOX_TOKEN must be set when RLGYM_SANDBOX_RUNNER_URL is set")
            platform.sandbox = SandboxClient.from_url(settings.sandbox_runner_url, token=settings.sandbox_token)
        elif settings.sandbox_local_docker:
            from .sandbox_client import SandboxClient

            platform.sandbox = SandboxClient.local_docker(settings.sandbox_image)
        sandbox_factory = platform.sandbox.env_factory if platform.sandbox is not None else None
        platform.envs = EnvManager(settings.data_dir, registry, sandbox_env_factory=sandbox_factory)

        if settings.queue_backend == "inline":
            if settings.env != "test" and not settings.allow_inline_queue:
                raise ConfigurationError(
                    "the inline queue runs agents inside the calling process and is only allowed with "
                    "RLGYM_ENV=test or RLGYM_ALLOW_INLINE_QUEUE=true"
                )
            platform.queue = InlineQueue(platform, concurrency=settings.worker_concurrency)
        elif connect_queue:
            platform.queue = await ArqQueue.connect(settings.redis_url)
        else:
            platform.queue = _NoQueue()
        return platform

    async def close(self) -> None:
        try:
            if self.queue is not None:
                await self.queue.close()
            await self.bus.close()
            if self.sandbox is not None:
                await self.sandbox.aclose()
            if self.redis is not None:
                await self.redis.aclose()
        finally:
            await self.engine.dispose()


class _NoQueue:
    """Used by processes that must not enqueue (the worker enqueues through its own Arq pool)."""

    backend = "none"

    async def enqueue(self, name: str, *args: Any, job_id: str | None = None) -> str | None:
        raise ConfigurationError(f"cannot enqueue {name!r}: this process has no job queue")

    async def close(self) -> None:
        return None
