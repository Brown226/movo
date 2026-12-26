from app.resource_limits import task_cpus, task_memory_bytes, task_tmpfs_size


def test_task_limits_defaults(monkeypatch) -> None:
    for name in ("MOVO_SANDBOX_TASK_MEMORY_MB", "MOVO_SANDBOX_TASK_CPUS", "MOVO_SANDBOX_TASK_TMPFS_MB"):
        monkeypatch.delenv(name, raising=False)
    assert task_memory_bytes() == 1024 * 1024 * 1024
    assert task_cpus() == 1
    assert task_tmpfs_size() == "64m"


def test_task_limits_env_overrides_and_bounds(monkeypatch) -> None:
    monkeypatch.setenv("MOVO_SANDBOX_TASK_MEMORY_MB", "2048")
    monkeypatch.setenv("MOVO_SANDBOX_TASK_CPUS", "4")
    monkeypatch.setenv("MOVO_SANDBOX_TASK_TMPFS_MB", "256")
    assert task_memory_bytes() == 2048 * 1024 * 1024
    assert task_cpus() == 4
    assert task_tmpfs_size() == "256m"

    monkeypatch.setenv("MOVO_SANDBOX_TASK_MEMORY_MB", "not-a-number")
    monkeypatch.setenv("MOVO_SANDBOX_TASK_CPUS", "99")
    monkeypatch.setenv("MOVO_SANDBOX_TASK_TMPFS_MB", "1")
    assert task_memory_bytes() == 1024 * 1024 * 1024
    assert task_cpus() == 16
    assert task_tmpfs_size() == "16m"
