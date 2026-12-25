"""Active global notifications for the user web and login page."""

from __future__ import annotations

import datetime
import os
from typing import Any

from fastapi import APIRouter, Header, HTTPException

from app.core.db import get_db
from app.services import notification_receipts
from app.services.end_user_session import resolve_session_user

router = APIRouter(tags=["notifications"])

COLLECTION = "system_notifications"
VALID_AUDIENCES = ("all", "users", "admins")


def _parse_timestamp(value: Any) -> datetime.datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        parsed = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.replace(tzinfo=datetime.timezone.utc) if parsed.tzinfo is None else parsed.astimezone(datetime.timezone.utc)


def _serialize(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(doc["_id"]),
        "title": doc.get("title", ""),
        "body": doc.get("body", ""),
        "kind": doc.get("kind", "info"),
        "audience": doc.get("audience", "all"),
        "version": doc.get("version", ""),
        "pinned": bool(doc.get("pinned", False)),
        "startsAt": doc.get("startsAt"),
        "endsAt": doc.get("endsAt"),
        "createdAt": doc.get("createdAt"),
    }


@router.get("/notifications")
async def active_notifications(audience: str = "users", history: bool = False) -> dict[str, Any]:
    if audience not in VALID_AUDIENCES:
        raise HTTPException(status_code=400, detail="invalid_notification_audience")
    docs = await get_db()[COLLECTION].find({"enabled": True}).sort([("createdAt", -1)]).to_list(length=300)
    now = datetime.datetime.now(datetime.timezone.utc)
    items: list[dict[str, Any]] = []
    for doc in docs:
        if doc.get("audience", "all") not in ("all", audience):
            continue
        if not history:
            starts_at = _parse_timestamp(doc.get("startsAt"))
            ends_at = _parse_timestamp(doc.get("endsAt"))
            if starts_at and now < starts_at:
                continue
            if ends_at and now > ends_at:
                continue
        items.append(_serialize(doc))
    return {"items": items, "serverVersion": os.getenv("MOVO_VERSION", "")}


@router.get("/notifications/receipts")
async def my_receipts(authorization: str | None = Header(default=None)) -> dict[str, list[str]]:
    resolved = await resolve_session_user(authorization)
    return await notification_receipts.user_receipts(get_db(), str(resolved["user"]["_id"]))


async def _mark(notification_id: str, authorization: str | None, *, acknowledge: bool) -> dict[str, Any]:
    resolved = await resolve_session_user(authorization)
    user = resolved["user"]
    return await notification_receipts.mark_receipt(
        get_db(),
        notification_id,
        user_id=str(user["_id"]),
        main_id=str(resolved.get("main_id") or user.get("main_id") or ""),
        username=str(user.get("login_name") or user.get("username") or ""),
        name=str(user.get("name") or user.get("display_name") or ""),
        acknowledge=acknowledge,
    )


@router.post("/notifications/{notification_id}/seen")
async def mark_seen(
    notification_id: str,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    return await _mark(notification_id, authorization, acknowledge=False)


@router.post("/notifications/{notification_id}/ack")
async def mark_acknowledged(
    notification_id: str,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    return await _mark(notification_id, authorization, acknowledge=True)
