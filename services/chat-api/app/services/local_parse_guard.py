"""Async guard that runs local file parsing off the event loop with bounded concurrency."""

from __future__ import annotations

import asyncio
import os
import threading
import time
from functools import lru_cache
from typing import Any, Callable


class LocalParseBusyError(RuntimeError):
    """Raised when local fallback parse slots stay occupied past the wait timeout."""


def configured_local_parse_limit() -> int:
    try:
        return max(1, int(os.getenv("MOVO_CHAT_LOCAL_PARSE_CONCURRENCY", "1")))
    except ValueError:
        return 1


def _configured_acquire_timeout() -> float:
    try:
        return max(0.0, float(os.getenv("MOVO_CHAT_LOCAL_PARSE_ACQUIRE_TIMEOUT_SECONDS", "60")))
    except ValueError:
        return 60.0


@lru_cache(maxsize=None)
def _semaphore_for(limit: int) -> threading.BoundedSemaphore:
    return threading.BoundedSemaphore(max(1, limit))


async def run_guarded_local_parse(fn: Callable[[], Any]) -> Any:
    """Acquire a bounded local-parse slot cancel-safely and run fn in a worker thread."""
    semaphore = _semaphore_for(configured_local_parse_limit())
    timeout = _configured_acquire_timeout()
    deadline = time.monotonic() + timeout
    while not semaphore.acquire(blocking=False):
        if time.monotonic() >= deadline:
            raise LocalParseBusyError("Local fallback parse slots are busy")
        await asyncio.sleep(0.05)
    try:
        return await asyncio.to_thread(fn)
    finally:
        semaphore.release()
