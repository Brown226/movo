"""Async in-process sliding-window rate limiter for public auth endpoints."""
from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque

from fastapi import HTTPException

_buckets: dict[str, deque[float]] = defaultdict(deque)
_lock = asyncio.Lock()


async def enforce_rate_limit(scope: str, key: str, limit: int, window_seconds: float) -> None:
    now = time.monotonic()
    bucket_key = f"{scope}:{key}"
    async with _lock:
        q = _buckets[bucket_key]
        cutoff = now - window_seconds
        while q and q[0] <= cutoff:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(status_code=429, detail="rate_limited")
        q.append(now)


def reset_rate_limits_for_tests() -> None:
    _buckets.clear()
