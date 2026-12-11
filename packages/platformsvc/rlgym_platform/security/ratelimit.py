"""Rate limiting: fixed one-minute windows, in Redis when available, otherwise per process."""

from __future__ import annotations

import time
from collections import defaultdict
from typing import Any


class RateLimiter:
    def __init__(self, redis: Any | None = None, *, clock=time.time) -> None:
        self._redis = redis
        self._clock = clock
        self._local: dict[str, tuple[int, int]] = defaultdict(lambda: (0, 0))

    async def hit(self, bucket: str, limit: int, *, window_seconds: int = 60) -> tuple[bool, int]:
        """Count one request. Returns ``(allowed, retry_after_seconds)``."""
        now = self._clock()
        window = int(now // window_seconds)
        retry_after = int(window_seconds - (now % window_seconds)) + 1
        if self._redis is not None:
            key = f"rlgym:rl:{bucket}:{window}"
            try:
                count = await self._redis.incr(key)
                if count == 1:
                    await self._redis.expire(key, window_seconds * 2)
                return count <= limit, retry_after
            except Exception:  # noqa: BLE001 - Redis down: fall back to the local counter
                pass
        seen_window, count = self._local[bucket]
        count = count + 1 if seen_window == window else 1
        self._local[bucket] = (window, count)
        if len(self._local) > 10_000:
            self._local = defaultdict(lambda: (0, 0), {k: v for k, v in self._local.items() if v[0] == window})
        return count <= limit, retry_after
