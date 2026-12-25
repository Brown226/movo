"""Read/acknowledgement receipts and audience statistics for global notifications."""

from __future__ import annotations

import datetime
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException

RECEIPTS_COLLECTION = "system_notification_receipts"
NOTIFICATIONS_COLLECTION = "system_notifications"
END_USER_COLLECTION = "end_users"
ADMIN_ACCOUNT_COLLECTION = "admin_accounts"


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _parse_notification_id(notification_id: str) -> ObjectId:
    try:
        return ObjectId(str(notification_id))
    except (InvalidId, TypeError) as exc:
        raise HTTPException(status_code=404, detail="notification_not_found") from exc


async def ensure_receipt_indexes(db: Any = None) -> None:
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
    oid = _parse_notification_id(notification_id)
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
    rows = await db[RECEIPTS_COLLECTION].find({"userId": str(user_id)}, {"notificationId": 1, "acknowledgedAt": 1}).to_list(length=500)
    return {
        "seenIds": [str(row.get("notificationId")) for row in rows],
        "ackIds": [str(row.get("notificationId")) for row in rows if row.get("acknowledgedAt")],
    }


def _person_from_end_user(doc: dict[str, Any]) -> dict[str, str]:
    return {
        "userId": str(doc.get("_id")),
        "username": str(doc.get("login_name") or ""),
        "name": str(doc.get("name") or ""),
    }


def _person_from_admin(doc: dict[str, Any]) -> dict[str, str]:
    return {
        "userId": str(doc.get("_id")),
        "username": str(doc.get("username") or ""),
        "name": str(doc.get("display_name") or doc.get("username") or ""),
    }


async def audience_people(db: Any, audience: str, main_id: str) -> list[dict[str, str]]:
    if audience == "admins":
        rows = await db[ADMIN_ACCOUNT_COLLECTION].find(
            {"main_id": main_id, "status": "active"}, {"_id": 1, "username": 1, "display_name": 1}
        ).to_list(length=5000)
        return [_person_from_admin(row) for row in rows]
    rows = await db[END_USER_COLLECTION].find(
        {"main_id": main_id, "status": "active"}, {"_id": 1, "login_name": 1, "name": 1}
    ).to_list(length=20000)
    return [_person_from_end_user(row) for row in rows]


def _notification_id(doc: dict[str, Any]) -> str:
    return str(doc.get("_id") or doc.get("id") or "")


async def notification_stats(
    db: Any,
    notifications: list[dict[str, Any]],
    *,
    main_id: str,
) -> dict[str, dict[str, int]]:
    totals: dict[str, set[str]] = {}
    receipt_rows = await db[RECEIPTS_COLLECTION].find({}).to_list(length=50000)
    by_notification: dict[str, dict[str, Any]] = {}
    for row in receipt_rows:
        by_notification.setdefault(str(row.get("notificationId")), {})[str(row.get("userId"))] = row

    result: dict[str, dict[str, int]] = {}
    for doc in notifications:
        notification_id = _notification_id(doc)
        audience = str(doc.get("audience") or "all")
        if audience not in totals:
            totals[audience] = {person["userId"] for person in await audience_people(db, audience, main_id)}
        people_ids = totals[audience]
        receipt_map = by_notification.get(notification_id, {})
        seen_ids = set(receipt_map) & people_ids
        ack_count = sum(1 for user_id in seen_ids if receipt_map[user_id].get("acknowledgedAt"))
        result[notification_id] = {
            "totalUsers": len(people_ids),
            "seenCount": len(seen_ids),
            "ackCount": ack_count,
            "unseenCount": len(people_ids) - len(seen_ids),
        }
    return result


async def notification_recipients(
    db: Any,
    doc: dict[str, Any],
    *,
    main_id: str,
) -> dict[str, Any]:
    notification_id = _notification_id(doc)
    audience = str(doc.get("audience") or "all")
    people = await audience_people(db, audience, main_id)
    people_map = {person["userId"]: person for person in people}
    receipt_rows = await db[RECEIPTS_COLLECTION].find({"notificationId": notification_id}).to_list(length=20000)

    acknowledged: list[dict[str, Any]] = []
    seen_only: list[dict[str, Any]] = []
    receipt_user_ids: set[str] = set()
    for row in receipt_rows:
        user_id = str(row.get("userId"))
        receipt_user_ids.add(user_id)
        person = people_map.get(user_id) or {
            "userId": user_id,
            "username": str(row.get("username") or ""),
            "name": str(row.get("name") or ""),
        }
        entry = {**person, "seenAt": row.get("seenAt"), "acknowledgedAt": row.get("acknowledgedAt")}
        if row.get("acknowledgedAt"):
            acknowledged.append(entry)
        else:
            seen_only.append(entry)

    unseen = [person for person in people if person["userId"] not in receipt_user_ids]
    total = len(people)
    seen_count = total - len(unseen)
    return {
        "stats": {
            "totalUsers": total,
            "seenCount": seen_count,
            "ackCount": sum(1 for item in acknowledged if item["userId"] in people_map),
            "unseenCount": len(unseen),
        },
        "acknowledged": acknowledged,
        "seen": seen_only,
        "unseen": unseen,
    }
