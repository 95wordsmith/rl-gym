"""Wake-up bus for live streaming (D-10).

Events are always persisted first (``run_events``); the bus only tells listeners that something new is
available, so a missed or duplicated notification can never lose or duplicate an event.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from collections import defaultdict
from collections.abc import AsyncIterator
from typing import Any, Protocol

logger = logging.getLogger("rlgym.platform.events")


def run_channel(run_id: str) -> str:
    return f"rlgym:run:{run_id}"


def batch_channel(batch_id: str) -> str:
    return f"rlgym:batch:{batch_id}"


def chat_channel(session_id: str) -> str:
    return f"rlgym:chat:{session_id}"


class Subscription(Protocol):
    async def wait(self, timeout: float) -> bool:
        """Block until something was published (``True``) or the timeout elapsed (``False``)."""


class EventBus(Protocol):
    async def publish(self, channel: str, message: dict[str, Any] | None = None) -> None: ...

    def subscribe(self, channel: str) -> contextlib.AbstractAsyncContextManager[Subscription]: ...

    async def close(self) -> None: ...


class _MemorySubscription:
    def __init__(self) -> None:
        self._event = asyncio.Event()

    def notify(self) -> None:
        self._event.set()

    async def wait(self, timeout: float) -> bool:
        try:
            await asyncio.wait_for(self._event.wait(), timeout)
        except TimeoutError:
            return False
        self._event.clear()
        return True


class MemoryBus:
    """In-process bus (tests, single-process development)."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[_MemorySubscription]] = defaultdict(set)

    async def publish(self, channel: str, message: dict[str, Any] | None = None) -> None:
        for subscription in list(self._subscribers.get(channel, ())):
            subscription.notify()

    @contextlib.asynccontextmanager
    async def subscribe(self, channel: str) -> AsyncIterator[Subscription]:
        subscription = _MemorySubscription()
        self._subscribers[channel].add(subscription)
        try:
            yield subscription
        finally:
            self._subscribers[channel].discard(subscription)
            if not self._subscribers[channel]:
                self._subscribers.pop(channel, None)

    async def close(self) -> None:
        self._subscribers.clear()


class _RedisSubscription:
    def __init__(self, pubsub: Any) -> None:
        self._pubsub = pubsub

    async def wait(self, timeout: float) -> bool:
        try:
            message = await self._pubsub.get_message(ignore_subscribe_messages=True, timeout=timeout)
        except Exception as exc:  # noqa: BLE001 - Redis hiccup: the caller falls back to polling the DB
            logger.warning("redis subscription error: %s", exc)
            await asyncio.sleep(min(timeout, 1.0))
            return False
        if message is None:
            return False
        # Drain whatever else is queued; one wake-up is enough.
        while await self._pubsub.get_message(ignore_subscribe_messages=True, timeout=0) is not None:
            pass
        return True


class RedisBus:
    def __init__(self, redis: Any) -> None:
        self._redis = redis

    async def publish(self, channel: str, message: dict[str, Any] | None = None) -> None:
        try:
            await self._redis.publish(channel, json.dumps(message or {}))
        except Exception as exc:  # noqa: BLE001 - streaming degrades to polling; the run must not fail
            logger.warning("redis publish failed: %s", exc)

    @contextlib.asynccontextmanager
    async def subscribe(self, channel: str) -> AsyncIterator[Subscription]:
        pubsub = self._redis.pubsub()
        await pubsub.subscribe(channel)
        try:
            yield _RedisSubscription(pubsub)
        finally:
            with contextlib.suppress(Exception):
                await pubsub.unsubscribe(channel)
                await pubsub.aclose()

    async def close(self) -> None:
        return None
