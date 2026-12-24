"""Regression: /sessions/search must not drop old sessions behind a fixed scan limit.

Previously the message scan was ``.sort("created_at", -1).limit(max((offset+limit)*12, 120))``,
so a burst of recent matching messages could hide an older session entirely.
This pins the grouped-by-session behaviour: every matching message counts, and
the older session still surfaces with its own snippet.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from bson import ObjectId

import app.api.endpoints.sessions as sessions_module
from app.api.endpoints.sessions import search_sessions

TENANT = "tenant-search-scan"
USER_ID = "user-search-scan"


def _scope_as(user_id: str, main_id: str):
    async def _fake(authorization, *, claimed_user_id, claimed_main_id):
        return str(user_id), str(main_id)

    return _fake


def _seed_session(harness, *, title: str, updated_at: datetime) -> ObjectId:
    doc = {
        "_id": ObjectId(),
        "user_id": USER_ID,
        "main_id": TENANT,
        "title": title,
        "created_at": updated_at,
        "updated_at": updated_at,
    }
    harness.run(harness.db.chat_sessions.insert_one(doc))
    return doc["_id"]


def _seed_message(harness, *, session_id: ObjectId, content: str, created_at: datetime, seq: int) -> None:
    harness.run(harness.db.chat_messages.insert_one({
        "_id": ObjectId(),
        "session_id": session_id,
        "user_id": USER_ID,
        "main_id": TENANT,
        "role": "user",
        "content": content,
        "seq": seq,
        "message_type": "normal",
        "created_at": created_at,
        "documents": [],
        "images": [],
    }))


def test_old_session_survives_more_than_scan_limit_recent_matches(real_mongo_db, monkeypatch):
    harness = real_mongo_db
    monkeypatch.setattr(sessions_module, "get_db", lambda: harness.db)
    monkeypatch.setattr(sessions_module, "_authorized_scope", _scope_as(USER_ID, TENANT))

    base = datetime(2026, 1, 1, 0, 0, 0)
    old_id = _seed_session(harness, title="old unrelated title", updated_at=base)
    _seed_message(
        harness, session_id=old_id, seq=1,
        content="this is the needle inside the old session discussion",
        created_at=base,
    )

    new_id = _seed_session(harness, title="new busy session", updated_at=base.replace(month=2))
    docs = [
        {
            "_id": ObjectId(),
            "session_id": new_id,
            "user_id": USER_ID,
            "main_id": TENANT,
            "role": "user",
            "content": f"needle repeated recent message number {index}",
            "seq": index + 1,
            "message_type": "normal",
            "created_at": base.replace(month=2) + timedelta(seconds=index),
            "documents": [],
            "images": [],
        }
        for index in range(300)
    ]
    harness.run(harness.db.chat_messages.insert_many(docs))

    response = harness.run(search_sessions(
        user_id=USER_ID,
        main_id=TENANT,
        main_id_snake=None,
        q="needle",
        limit=20,
        offset=0,
        authorization=f"bearer {USER_ID}",
    ))

    items = response.data["items"]
    by_id = {item.id: item for item in items}
    assert str(new_id) in by_id
    assert str(old_id) in by_id
    assert by_id[str(new_id)].matched_message_count == 300
    assert by_id[str(old_id)].matched_message_count == 1
    assert "old session" in " | ".join(by_id[str(old_id)].snippets)