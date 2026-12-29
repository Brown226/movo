"""Bounded concurrency guard for synchronous HTTP markdown parsing."""

from __future__ import annotations

import threading
from contextlib import contextmanager
from functools import lru_cache
from typing import Iterator

from app.core.config import settings


class SyncParseBusyError(RuntimeError):
    """Raised when synchronous parse slots stay full past the wait timeout."""


@lru_cache(maxsize=None)
def _semaphore_for(limit: int) -> threading.BoundedSemaphore:
    return threading.BoundedSemaphore(max(1, limit))


def sync_parse_semaphore() -> threading.BoundedSemaphore:
    return _semaphore_for(max(1, int(settings.sync_parse_max_concurrency)))


@contextmanager
def sync_parse_slot() -> Iterator[None]:
    semaphore = sync_parse_semaphore()
    timeout = max(0, int(settings.sync_parse_acquire_timeout_seconds))
    acquired = semaphore.acquire(timeout=timeout)
    if not acquired:
        raise SyncParseBusyError("Synchronous parse concurrency limit reached")
    try:
        yield
    finally:
        semaphore.release()
