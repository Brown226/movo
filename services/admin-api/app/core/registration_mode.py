"""Server-owned registration mode shared by admin-api and chat-api."""

from __future__ import annotations

import datetime
from typing import Any

from fastapi import HTTPException

SETTINGS_COLLECTION = "system_settings"
DOCUMENT_ID = "registration_mode"
VALID_MODES = ("self", "invite")


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


async def read_registration_mode(db: Any) -> str:
    row = await db[SETTINGS_COLLECTION].find_one({"_id": DOCUMENT_ID})
    mode = str((row or {}).get("mode") or "self")
    return mode if mode in VALID_MODES else "self"


async def update_registration_mode(db: Any, mode: str) -> str:
    if mode not in VALID_MODES:
        raise HTTPException(status_code=400, detail="invalid_registration_mode")
    await db[SETTINGS_COLLECTION].update_one(
        {"_id": DOCUMENT_ID},
        {"$set": {"mode": mode, "updated_at": _now()}, "$setOnInsert": {"created_at": _now()}},
        upsert=True,
    )
    return mode


async def require_invite_registration_enabled(db: Any) -> None:
    if await read_registration_mode(db) != "invite":
        raise HTTPException(status_code=403, detail="invite_registration_disabled")
