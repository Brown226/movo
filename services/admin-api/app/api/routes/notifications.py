from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_current_admin_user
from app.core.db import get_db
from app.core import notifications
from app.services import notification_receipts

router = APIRouter()


@router.get("/notifications")
async def list_all_notifications(current_user: dict = Depends(get_current_admin_user)) -> dict[str, Any]:
    items = await notifications.list_notifications(get_db())
    stats = await notification_receipts.notification_stats(get_db(), items, main_id=_admin_main_id(current_user))
    return {"items": [{**item, "stats": stats.get(item["id"])} for item in items]}


@router.get("/notifications/receipts")
async def my_receipts(current_user: dict = Depends(get_current_admin_user)) -> dict[str, list[str]]:
    return await notification_receipts.user_receipts(get_db(), _admin_user_id(current_user))


@router.post("/notifications")
async def create_notification(
    payload: dict[str, Any],
    current_user: dict = Depends(get_current_admin_user),
) -> dict[str, Any]:
    created_by = str(current_user.get("username") or current_user.get("display_name") or "")
    return {"item": await notifications.create_notification(get_db(), payload, created_by=created_by)}


@router.put("/notifications/{notification_id}")
async def update_notification(
    notification_id: str,
    payload: dict[str, Any],
    _current_user: dict = Depends(get_current_admin_user),
) -> dict[str, Any]:
    return {"item": await notifications.update_notification(get_db(), notification_id, payload)}


@router.delete("/notifications/{notification_id}")
async def delete_notification(
    notification_id: str,
    _current_user: dict = Depends(get_current_admin_user),
) -> dict[str, bool]:
    await notifications.delete_notification(get_db(), notification_id)
    return {"success": True}


@router.get("/notifications/{notification_id}/recipients")
async def notification_recipients(
    notification_id: str,
    current_user: dict = Depends(get_current_admin_user),
) -> dict[str, Any]:
    db = get_db()
    from bson import ObjectId
    from bson.errors import InvalidId

    try:
        oid = ObjectId(notification_id)
    except InvalidId as exc:
        raise HTTPException(status_code=404, detail="notification_not_found") from exc
    doc = await db[notifications.COLLECTION].find_one({"_id": oid})
    if doc is None:
        raise HTTPException(status_code=404, detail="notification_not_found")
    return await notification_receipts.notification_recipients(db, doc, main_id=_admin_main_id(current_user))


@router.post("/notifications/{notification_id}/seen")
async def mark_seen(
    notification_id: str,
    current_user: dict = Depends(get_current_admin_user),
) -> dict[str, Any]:
    return await _mark(current_user, notification_id, acknowledge=False)


@router.post("/notifications/{notification_id}/ack")
async def mark_acknowledged(
    notification_id: str,
    current_user: dict = Depends(get_current_admin_user),
) -> dict[str, Any]:
    return await _mark(current_user, notification_id, acknowledge=True)


@router.get("/public/notifications")
async def public_notifications(audience: str = "users") -> dict[str, Any]:
    return {"items": await notifications.active_notifications(get_db(), audience=audience)}


def _admin_user_id(current_user: dict) -> str:
    return str(current_user.get("_id") or current_user.get("id") or current_user.get("username") or "")


def _admin_main_id(current_user: dict) -> str:
    return str(current_user.get("main_id") or "10001")


async def _mark(current_user: dict, notification_id: str, *, acknowledge: bool) -> dict[str, Any]:
    return await notification_receipts.mark_receipt(
        get_db(),
        notification_id,
        user_id=_admin_user_id(current_user),
        main_id=_admin_main_id(current_user),
        username=str(current_user.get("username") or ""),
        name=str(current_user.get("display_name") or current_user.get("username") or ""),
        acknowledge=acknowledge,
    )
