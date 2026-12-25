"""User read/acknowledgement receipts for global notifications."""

from __future__ import annotations

import datetime
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException

RECEIPTS_COLLECTION = "system_notification_receipts"
NOTIFICATIONS_COLLECTION = "system_notifications"


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


async def ensure_indexes(db: Any = None) -> None:
    if db is None:
        from app.core.db import get_db

        db = get_db()
    await db[RECEIPTS_COLLECTION].create_index(
        [("notificationId", 1), ("userId", 1)],
        unique=True,
        name="uniq_notification_user_receipt",
    )


async def mark_receipt(
    db: Any,
    notification_id: str,
    *,
    user_id: str,
    main_id: str,
    username: str,
    name: str,
    acknowledge: bool,
) -> dict[str, Any]:
    try:
        oid = ObjectId(str(notification_id))
    except (InvalidId, TypeError) as exc:
        raise HTTPException(status_code=404, detail="notification_not_found") from exc
    notification = await db[NOTIFICATIONS_COLLECTION].find_one({"_id": oid}, {"_id": 1})
    if notification is None:
        raise HTTPException(status_code=404, detail="notification_not_found")
    now = _now_iso()
    query = {"notificationId": str(oid), "userId": str(user_id)}
    await db[RECEIPTS_COLLECTION].update_one(
        query,
        {
            "$set": {"mainId": main_id, "username": username, "name": name, "updatedAt": now},
            "$setOnInsert": {"seenAt": now, "createdAt": now},
        },
        upsert=True,
    )
    if acknowledge:
        await db[RECEIPTS_COLLECTION].update_one(
            {**query, "acknowledgedAt": None},
            {"$set": {"acknowledgedAt": now}},
        )
    row = await db[RECEIPTS_COLLECTION].find_one(query) or {}
    return {
        "notificationId": str(oid),
        "userId": str(user_id),
        "seenAt": row.get("seenAt"),
        "acknowledgedAt": row.get("acknowledgedAt"),
    }


async def user_receipts(db: Any, user_id: str) -> dict[str, list[str]]:
    rows = await db[RECEIPTS_COLLECTION].find(
        {"userId": str(user_id)}, {"notificationId": 1, "acknowledgedAt": 1}
    ).to_list(length=500)
    return {
        "seenIds": [str(row.get("notificationId")) for row in rows],
        "ackIds": [str(row.get("notificationId")) for row in rows if row.get("acknowledgedAt")],
    }
