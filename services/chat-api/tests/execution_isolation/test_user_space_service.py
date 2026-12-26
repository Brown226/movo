from __future__ import annotations

from pathlib import Path

import pytest

from app.execution_isolation.personal_space import (
    conversation_space_key,
    ensure_personal_capacity,
    personal_space_key,
    personal_space_root,
    user_space_limit_bytes,
)
from app.services import user_space_service


def test_user_space_limit_prefers_new_variable(monkeypatch) -> None:
    monkeypatch.setenv("MOVO_PERSONAL_SPACE_MAX_BYTES", "2000000")
    monkeypatch.setenv("MOVO_USER_SPACE_MAX_BYTES", "3000000")
    assert user_space_limit_bytes() == 3000000
    monkeypatch.delenv("MOVO_USER_SPACE_MAX_BYTES")
    assert user_space_limit_bytes() == 2000000


def test_personal_capacity_accepts_explicit_limit(tmp_path: Path) -> None:
    root = tmp_path / "personal"
    root.mkdir()
    (root / "a.bin").write_bytes(b"1234")
    ensure_personal_capacity(root, 6, limit=10)
    with pytest.raises(ValueError, match="storage limit"):
        ensure_personal_capacity(root, 7, limit=10)


def test_delete_execution_paths_blocks_traversal(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("MOVO_SANDBOX_WORKSPACE_ROOT", str(tmp_path))
    root = personal_space_root("tenant", "alice")
    target = root / "work" / "report.txt"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"hello")
    outside = tmp_path / "outside.txt"
    outside.write_bytes(b"keep")
    result = user_space_service.delete_execution_paths("tenant", "alice", [
        "work/report.txt", "../outside.txt", str(outside),
    ])
    assert result == {"deleted": 1, "freedBytes": 5}
    assert not target.exists()
    assert outside.read_bytes() == b"keep"


def test_clear_execution_scopes_keep_other_files(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("MOVO_SANDBOX_WORKSPACE_ROOT", str(tmp_path))
    conversation_id = "64b7f0c2a4f0d3e2a1b2c3d4"
    key = personal_space_key("tenant", "alice")
    root = tmp_path / "personal" / key
    conversation = root / "conversations" / conversation_space_key(conversation_id)
    (conversation / "outputs").mkdir(parents=True)
    (conversation / "outputs" / "deck.pptx").write_bytes(b"123456")
    work = root / "work"
    work.mkdir(parents=True)
    (work / "notes.txt").write_bytes(b"abc")
    cleared = user_space_service.clear_execution_space("tenant", "alice", "conversation", conversation_id)
    assert cleared["freedBytes"] == 6
    assert not conversation.exists()
    assert (work / "notes.txt").read_bytes() == b"abc"
    cleared = user_space_service.clear_execution_space("tenant", "alice", "workspace")
    assert cleared["freedBytes"] == 3
    assert not (work / "notes.txt").exists()
