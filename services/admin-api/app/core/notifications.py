"""Server-owned global notifications shared by admin-api and chat-api."""

from __future__ import annotations

import datetime
from typing import Any

from fastapi import HTTPException

COLLECTION = "system_notifications"
VALID_KINDS = ("info", "warning", "maintenance", "release")
VALID_AUDIENCES = ("all", "users", "admins")
MAX_TITLE_LENGTH = 120
MAX_BODY_LENGTH = 2000
MAX_VERSION_LENGTH = 40


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def parse_timestamp(value: Any, field: str) -> datetime.datetime | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise HTTPException(status_code=400, detail=f"invalid_{field}")
    try:
        parsed = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"invalid_{field}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.timezone.utc)
    return parsed.astimezone(datetime.timezone.utc)


def normalize_payload(payload: dict[str, Any], *, existing: dict[str, Any] | None = None) -> dict[str, Any]:
    base = existing or {}
    title = str(payload.get("title", base.get("title", "")) or "").strip()
    body = str(payload.get("body", base.get("body", "")) or "").strip()
    kind = str(payload.get("kind", base.get("kind", "info")) or "info").strip()
    audience = str(payload.get("audience", base.get("audience", "all")) or "all").strip()
    version = str(payload.get("version", base.get("version", "")) or "").strip()
    enabled = bool(payload.get("enabled", base.get("enabled", True)))
    pinned = bool(payload.get("pinned", base.get("pinned", False)))

    if not title or len(title) > MAX_TITLE_LENGTH:
        raise HTTPException(status_code=400, detail="invalid_notification_title")
    if not body or len(body) > MAX_BODY_LENGTH:
        raise HTTPException(status_code=400, detail="invalid_notification_body")
    if kind not in VALID_KINDS:
        raise HTTPException(status_code=400, detail="invalid_notification_kind")
    if audience not in VALID_AUDIENCES:
        raise HTTPException(status_code=400, detail="invalid_notification_audience")
    if len(version) > MAX_VERSION_LENGTH:
        raise HTTPException(status_code=400, detail="invalid_notification_version")

    raw_start = payload.get("startsAt", base.get("startsAt"))
    raw_end = payload.get("endsAt", base.get("endsAt"))
    starts_at = parse_timestamp(raw_start, "starts_at")
    ends_at = parse_timestamp(raw_end, "ends_at")
    if starts_at and ends_at and starts_at >= ends_at:
        raise HTTPException(status_code=400, detail="invalid_notification_window")

    return {
        "title": title,
        "body": body,
        "kind": kind,
        "audience": audience,
        "version": version,
        "enabled": enabled,
        "pinned": pinned,
        "startsAt": starts_at.isoformat() if starts_at else None,
        "endsAt": ends_at.isoformat() if ends_at else None,
    }


def serialize_notification(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(doc["_id"]),
        "title": doc.get("title", ""),
        "body": doc.get("body", ""),
        "kind": doc.get("kind", "info"),
        "audience": doc.get("audience", "all"),
        "version": doc.get("version", ""),
        "enabled": bool(doc.get("enabled", True)),
        "pinned": bool(doc.get("pinned", False)),
        "startsAt": doc.get("startsAt"),
        "endsAt": doc.get("endsAt"),
        "createdBy": doc.get("createdBy", ""),
        "createdAt": doc.get("createdAt"),
        "updatedAt": doc.get("updatedAt"),
    }


def is_active(doc: dict[str, Any], *, audience: str, now: datetime.datetime | None = None) -> bool:
    if not doc.get("enabled", True):
        return False
    doc_audience = doc.get("audience", "all")
    if doc_audience not in ("all", audience):
        return False
    current = now or _now()
    for field in ("startsAt", "endsAt"):
        raw = doc.get(field)
        if not raw:
            continue
        parsed = parse_timestamp(raw, field)
        if field == "startsAt" and parsed and current < parsed:
            return False
        if field == "endsAt" and parsed and current > parsed:
            return False
    return True


async def list_notifications(db: Any) -> list[dict[str, Any]]:
    docs = await db[COLLECTION].find({}).sort([("pinned", -1), ("createdAt", -1)]).to_list(length=200)
    return [serialize_notification(doc) for doc in docs]


async def active_notifications(db: Any, *, audience: str = "all") -> list[dict[str, Any]]:
    if audience not in VALID_AUDIENCES:
        raise HTTPException(status_code=400, detail="invalid_notification_audience")
    docs = await db[COLLECTION].find({"enabled": True}).sort([("pinned", -1), ("createdAt", -1)]).to_list(length=100)
    now = _now()
    return [
        serialize_notification(doc)
        for doc in docs
        if is_active(doc, audience=audience, now=now)
    ]


async def create_notification(db: Any, payload: dict[str, Any], *, created_by: str) -> dict[str, Any]:
    values = normalize_payload(payload)
    now = _now().isoformat()
    doc = {**values, "createdBy": created_by, "createdAt": now, "updatedAt": now}
    result = await db[COLLECTION].insert_one(doc)
    doc["_id"] = result.inserted_id
    return serialize_notification(doc)


async def update_notification(db: Any, notification_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    from bson import ObjectId
    from bson.errors import InvalidId

    try:
        oid = ObjectId(notification_id)
    except InvalidId as exc:
        raise HTTPException(status_code=404, detail="notification_not_found") from exc
    existing = await db[COLLECTION].find_one({"_id": oid})
    if existing is None:
        raise HTTPException(status_code=404, detail="notification_not_found")
    values = normalize_payload(payload, existing=existing)
    values["updatedAt"] = _now().isoformat()
    await db[COLLECTION].update_one({"_id": oid}, {"$set": values})
    return serialize_notification({**existing, **values})


async def delete_notification(db: Any, notification_id: str) -> None:
    from bson import ObjectId
    from bson.errors import InvalidId

    try:
        oid = ObjectId(notification_id)
    except InvalidId as exc:
        raise HTTPException(status_code=404, detail="notification_not_found") from exc
    result = await db[COLLECTION].delete_one({"_id": oid})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="notification_not_found")
