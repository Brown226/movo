import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services import document_access


class _Cursor:
    def __init__(self, rows):
        self.rows = rows

    async def to_list(self, length=None):
        return self.rows


class _Messages:
    def __init__(self, rows):
        self.rows = rows

    def find(self, query, projection=None):
        matched = []
        for row in self.rows:
            if row.get("main_id") != query["main_id"]:
                continue
            if any(path in str(row.get("content") or "") for path in (query.get("$or", [{}])[0].get("artifacts.object_path"),)):
                matched.append(row)
        return _Cursor(matched)


class _Database:
    def __init__(self, rows):
        self.chat_messages = _Messages(rows)


class _Authorizer:
    def __init__(self, roles):
        self.roles = roles

    async def authorize_read(self, session_id, *, tenant_id, user_id):
        role = self.roles.get(session_id)
        if role is None:
            raise LookupError("session_not_found")
        return SimpleNamespace(role=role)


def test_owner_prefix_is_allowed_for_read_and_write():
    principal = SimpleNamespace(user_id="alice", main_id="tenant-1")
    db = _Database([])
    assert asyncio.run(document_access.assert_object_path_access(
        db, principal=principal, object_path="alice/doc.md", write=True,
    )) == "alice/doc.md"


@pytest.mark.parametrize("path", ["", "../secrets.txt", "alice/../bob/doc.md", "alice\\doc.md"])
def test_unsafe_object_paths_are_denied(path):
    principal = SimpleNamespace(user_id="alice", main_id="tenant-1")
    with pytest.raises(HTTPException) as denied:
        asyncio.run(document_access.assert_object_path_access(
            _Database([]), principal=principal, object_path=path,
        ))
    assert denied.value.status_code == 403
    assert denied.value.detail == "artifact_access_denied"


def test_shared_session_artifact_allows_read_but_not_write_for_participant(monkeypatch):
    monkeypatch.setattr(
        document_access, "SessionReadAuthorizer",
        lambda db: _Authorizer({"507f1f77bcf86cd799439011": "participant"}),
    )
    principal = SimpleNamespace(user_id="bob", main_id="tenant-1")
    rows = [{
        "main_id": "tenant-1",
        "session_id": "507f1f77bcf86cd799439011",
        "content": "alice/shared.pptx",
    }]
    assert asyncio.run(document_access.assert_object_path_access(
        _Database(rows), principal=principal, object_path="alice/shared.pptx",
    )) == "alice/shared.pptx"
    with pytest.raises(HTTPException) as denied:
        asyncio.run(document_access.assert_object_path_access(
            _Database(rows), principal=principal, object_path="alice/shared.pptx", write=True,
        ))
    assert denied.value.status_code == 403


def test_other_users_artifact_without_authorized_session_is_denied(monkeypatch):
    monkeypatch.setattr(document_access, "SessionReadAuthorizer", lambda db: _Authorizer({}))
    principal = SimpleNamespace(user_id="bob", main_id="tenant-1")
    rows = [{
        "main_id": "tenant-2",
        "session_id": "507f1f77bcf86cd799439012",
        "content": "alice/private.docx",
    }]
    with pytest.raises(HTTPException) as denied:
        asyncio.run(document_access.assert_object_path_access(
            _Database(rows), principal=principal, object_path="alice/private.docx",
        ))
    assert denied.value.status_code == 403
    assert denied.value.detail == "artifact_access_denied"
