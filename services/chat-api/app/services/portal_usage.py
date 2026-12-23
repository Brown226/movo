"""Server-side storage and validation for employee app-portal usage events."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from bson import ObjectId
from pymongo.errors import DuplicateKeyError, OperationFailure
from pydantic import BaseModel, Field

from app.api.principal import ApiPrincipal
from app.core.db import get_db

USAGE_COLLECTION = "portal_app_usage"
HEALTH_COLLECTION = "portal_app_health_events"
APP_COLLECTION = "portal_apps"
CATEGORY_COLLECTION = "portal_app_categories"

RETENTION_DAYS = 180
MAX_HEARTBEAT_GAP_SECONDS = 60.0
MAX_SESSION_ACTIVE_SECONDS = 12 * 3600.0


class PortalEventItem(BaseModel):
    type: Literal["open", "heartbeat", "close", "load_timeout", "jump_out"]
    sessionId: str = Field(min_length=1, max_length=64)
    appId: str = Field(min_length=1, max_length=64)
    openMode: Literal["iframe", "window"] = "iframe"
    openChannel: Literal["card", "card_new_window", "jump_out"] = "card"
    fromSearch: bool = False
    reason: Literal["back", "switch", "unload"] = "back"


class PortalEventsBatchRequest(BaseModel):
    events: list[PortalEventItem] = Field(min_length=1, max_length=50)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware(value: Any) -> datetime | None:
    if not isinstance(value, datetime):
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def _to_oid(value: str) -> Any:
    try:
        return ObjectId(str(value))
    except Exception:
        return value


async def ensure_portal_usage_indexes(db: Any) -> None:
    """Create idempotent indexes shared with the admin-side analytics queries."""
    try:
        await db[USAGE_COLLECTION].create_index(
            [("main_id", 1), ("session_id", 1)], unique=True, name="portal_usage_main_session_unique"
        )
        await db[USAGE_COLLECTION].create_index(
            [("main_id", 1), ("started_at", -1)], name="portal_usage_main_time"
        )
        await db[USAGE_COLLECTION].create_index(
            [("main_id", 1), ("app_id", 1), ("started_at", -1)], name="portal_usage_main_app_time"
        )
        await db[USAGE_COLLECTION].create_index(
            [("expires_at", 1)], expireAfterSeconds=0, name="portal_usage_ttl"
        )
        await db[HEALTH_COLLECTION].create_index(
            [("main_id", 1), ("occurred_at", -1)], name="portal_health_main_time"
        )
        await db[HEALTH_COLLECTION].create_index(
            [("main_id", 1), ("app_id", 1), ("occurred_at", -1)], name="portal_health_main_app_time"
        )
        await db[HEALTH_COLLECTION].create_index(
            [("expires_at", 1)], expireAfterSeconds=0, name="portal_health_ttl"
        )
    except OperationFailure:
        # A concurrent worker may have created an identical index first.
        pass


def _active_delta_seconds(usage: dict[str, Any], now: datetime) -> float:
    last_active = _as_aware(usage.get("last_active_at"))
    if last_active is None:
        return 0.0
    delta = (now - last_active).total_seconds()
    if delta < 0 or delta > MAX_HEARTBEAT_GAP_SECONDS:
        return 0.0
    return delta


class PortalUsageService:
    def __init__(self) -> None:
        self._index_lock = asyncio.Lock()
        self._indexes_ready = False

    async def _ensure_indexes_once(self, db: Any) -> None:
        if self._indexes_ready:
            return
        async with self._index_lock:
            if not self._indexes_ready:
                await ensure_portal_usage_indexes(db)
                self._indexes_ready = True

    async def record_events(
        self, *, principal: ApiPrincipal, events: list[PortalEventItem], db: Any | None = None
    ) -> dict[str, int]:
        db = db if db is not None else get_db()
        await self._ensure_indexes_once(db)

        main_id = principal.main_id
        user_id = principal.user_id
        accepted = 0

        need_snapshots = any(e.type == "open" for e in events)
        apps_by_id: dict[str, dict[str, Any]] = {}
        category_names: dict[str, str] = {}
        user_info: dict[str, str] = {}

        if need_snapshots:
            apps = await db[APP_COLLECTION].find({"main_id": main_id}).to_list(length=2000)
            apps_by_id = {str(a["_id"]): a for a in apps}
            cats = await db[CATEGORY_COLLECTION].find({"main_id": main_id}).to_list(length=1000)
            category_names = {str(c["_id"]): str(c.get("name") or "") for c in cats}
            user_doc = await db["end_users"].find_one({"_id": _to_oid(user_id), "main_id": main_id}) or {}
            dept_id = str(user_doc.get("primary_org_id") or "")
            dept_name = ""
            if dept_id:
                dept_doc = await db["org_units"].find_one({"_id": dept_id, "main_id": main_id})
                if not dept_doc:
                    dept_doc = await db["org_units"].find_one({"_id": _to_oid(dept_id), "main_id": main_id})
                dept_name = str((dept_doc or {}).get("name") or "")
            user_info = {
                "username": str(user_doc.get("login_name") or ""),
                "user_name": str(user_doc.get("name") or user_doc.get("login_name") or ""),
                "dept_id": dept_id,
                "dept_name": dept_name,
            }

        for event in events:
            now = _utcnow()
            if event.type == "open":
                app = apps_by_id.get(str(event.appId))
                if not app:
                    continue
                open_mode = "window" if (
                    event.openMode == "window"
                    or event.openChannel in {"card_new_window", "jump_out"}
                    or app.get("open_mode") == "window"
                ) else "iframe"
                doc = {
                    "main_id": main_id,
                    "session_id": event.sessionId,
                    "app_id": str(app["_id"]),
                    "app_name": str(app.get("name") or ""),
                    "category_id": str(app.get("category_id") or ""),
                    "category_name": category_names.get(str(app.get("category_id") or ""), ""),
                    "user_id": user_id,
                    **user_info,
                    "open_mode": open_mode,
                    "open_channel": event.openChannel,
                    "from_search": bool(event.fromSearch),
                    "started_at": now,
                    "last_active_at": now,
                    "active_seconds": 0.0,
                    "heartbeat_count": 0,
                    "closed_at": None,
                    "close_reason": None,
                    "expires_at": now + timedelta(days=RETENTION_DAYS),
                }
                try:
                    result = await db[USAGE_COLLECTION].update_one(
                        {"main_id": main_id, "session_id": event.sessionId},
                        {"$setOnInsert": doc},
                        upsert=True,
                    )
                except DuplicateKeyError:
                    continue
                if getattr(result, "upserted_id", None) is not None:
                    accepted += 1
            elif event.type in {"heartbeat", "close"}:
                usage = await db[USAGE_COLLECTION].find_one({"main_id": main_id, "session_id": event.sessionId})
                if not usage:
                    continue
                update: dict[str, Any] = {"last_active_at": now}
                if usage.get("open_mode") == "iframe":
                    current = float(usage.get("active_seconds") or 0.0)
                    add = _active_delta_seconds(usage, now) if not usage.get("closed_at") else 0.0
                    new_total = min(current + add, MAX_SESSION_ACTIVE_SECONDS)
                    update["active_seconds"] = round(new_total, 2)
                    if event.type == "heartbeat":
                        update["heartbeat_count"] = int(usage.get("heartbeat_count") or 0) + 1
                if event.type == "close" and not usage.get("closed_at"):
                    update["closed_at"] = now
                    update["close_reason"] = event.reason
                await db[USAGE_COLLECTION].update_one(
                    {"_id": usage["_id"]}, {"$set": update}
                )
                accepted += 1
            else:
                # Health events: load timeout and jump-out from iframe view.
                usage = await db[USAGE_COLLECTION].find_one({"main_id": main_id, "session_id": event.sessionId}) or {}
                health_doc = {
                    "main_id": main_id,
                    "session_id": event.sessionId,
                    "type": event.type,
                    "app_id": str(usage.get("app_id") or event.appId),
                    "app_name": str(usage.get("app_name") or ""),
                    "open_mode": str(usage.get("open_mode") or event.openMode or "iframe"),
                    "user_id": user_id,
                    "username": str(usage.get("username") or ""),
                    "user_name": str(usage.get("user_name") or ""),
                    "dept_name": str(usage.get("dept_name") or ""),
                    "occurred_at": now,
                    "expires_at": now + timedelta(days=RETENTION_DAYS),
                }
                await db[HEALTH_COLLECTION].insert_one(health_doc)
                accepted += 1

        return {"accepted": accepted}


portal_usage_service = PortalUsageService()
