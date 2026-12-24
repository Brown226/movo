"""Object-path authorization for document endpoints (prevents cross-user IDOR)."""
from __future__ import annotations

from typing import Any
from urllib.parse import unquote

from bson import ObjectId
from fastapi import HTTPException

from app.dsh_runtime.session_access import SessionReadAuthorizer, SessionReadDeniedError
from app.enterprise_capabilities.artifacts.references import safe_owner_prefix


async def assert_object_path_access(
    db: Any,
    *,
    principal: Any,
    object_path: str,
    write: bool = False,
) -> str:
    path = unquote(str(object_path or "")).strip().lstrip("/")
    if not path or "\\" in path or ".." in path.split("/"):
        raise HTTPException(status_code=403, detail="artifact_access_denied")

    user_id = str(principal.user_id or "")
    main_id = str(principal.main_id or "")
    owner_prefix = safe_owner_prefix(user_id)
    if path.startswith(owner_prefix):
        return path

    authorizer = SessionReadAuthorizer(db)
    try:
        candidates = await db.chat_messages.find(
            {"main_id": main_id, "$or": [
                {"artifacts.object_path": path},
                {"content": {"$regex": _literal_regex(path)}},
            ]},
            {"session_id": 1},
        ).to_list(length=20)
    except Exception:
        candidates = []

    seen_sessions: set[str] = set()
    for row in candidates or []:
        raw_sid = row.get("session_id")
        if raw_sid is None:
            continue
        sid = str(raw_sid)
        if sid in seen_sessions:
            continue
        seen_sessions.add(sid)
        try:
            lease = await authorizer.authorize_read(sid, tenant_id=main_id, user_id=user_id)
        except Exception:
            continue
        if write and lease.role != "owner":
            continue
        return path

    raise HTTPException(status_code=403, detail="artifact_access_denied")


def _literal_regex(value: str) -> str:
    import re
    return re.escape(value)


def object_id_or_none(value: str):
    return ObjectId(value) if ObjectId.is_valid(str(value or "")) else None
