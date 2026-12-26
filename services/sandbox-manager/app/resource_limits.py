"""Configurable resource limits for disposable sandbox containers."""

from __future__ import annotations

import os


def _env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.environ.get(name, str(default)))
    except ValueError:
        value = default
    return max(minimum, min(value, maximum))


def task_memory_bytes() -> int:
    return _env_int("MOVO_SANDBOX_TASK_MEMORY_MB", 1024, 256, 16384) * 1024 * 1024


def task_cpus() -> int:
    return _env_int("MOVO_SANDBOX_TASK_CPUS", 1, 1, 16)


def task_tmpfs_size() -> str:
    return f"{_env_int('MOVO_SANDBOX_TASK_TMPFS_MB', 64, 16, 4096)}m"
