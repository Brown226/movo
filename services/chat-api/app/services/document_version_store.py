"""Immutable text/blueprint version snapshots for deliverables."""
from __future__ import annotations

import datetime
import hashlib
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId

VERSIONS_COLLECTION = "document_versions"
COUNTERS_COLLECTION = "document_version_counters"
MAX_VERSIONS_PER_OBJECT = 50
MAX_VERSION_BYTES = 5 * 1024 * 1024


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _iso(value: Any) -> str:
    if isinstance(value, datetime.datetime):
        return value.isoformat()
    return str(value or "")


def serialize_version(doc: dict[str, Any], *, include_content: bool = False) -> dict[str, Any]:
    data = {
        "id": str(doc.get("_id") or ""),
        "version": int(doc.get("version") or 0),
        "object_path": str(doc.get("object_path") or ""),
        "sha256": str(doc.get("sha256") or ""),
        "size": int(doc.get("size") or 0),
        "content_type": str(doc.get("content_type") or "text/plain"),
        "label": str(doc.get("label") or ""),
        "source": str(doc.get("source") or "manual"),
        "created_at": _iso(doc.get("created_at")),
    }
    if include_content:
        data["content"] = str(doc.get("content") or "")
    return data


async def record_document_version(
    db: Any,
    *,
    main_id: str,
    user_id: str,
    object_path: str,
    content: str,
    content_type: str = "text/markdown",
    label: str = "",
    source: str = "manual",
) -> dict[str, Any]:
    text = str(content or "")
    raw = text.encode("utf-8")
    if len(raw) > MAX_VERSION_BYTES:
        raise ValueError("version_content_too_large")
    counter = await db[COUNTERS_COLLECTION].find_one_and_update(
        {"_id": f"{main_id}:{object_path}"},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=True,
    )
    version_no = int((counter or {}).get("seq") or 1)
    doc = {
        "main_id": str(main_id or ""),
        "object_path": str(object_path),
        "version": version_no,
        "content": text,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "size": len(raw),
        "content_type": str(content_type or "text/markdown"),
        "label": str(label or "")[:200],
        "source": str(source or "manual")[:40],
        "user_id": str(user_id or ""),
        "created_at": _now(),
    }
    result = await db[VERSIONS_COLLECTION].insert_one(doc)
    doc["_id"] = result.inserted_id

    try:
        stale = await db[VERSIONS_COLLECTION].find(
            {"main_id": doc["main_id"], "object_path": doc["object_path"]},
            {"_id": 1},
        ).sort("version", -1).skip(MAX_VERSIONS_PER_OBJECT).to_list(length=200)
        stale_ids = [item["_id"] for item in stale]
        if stale_ids:
            await db[VERSIONS_COLLECTION].delete_many({"_id": {"$in": stale_ids}})
    except Exception:
        pass
    return serialize_version(doc)


async def get_version_by_id(db: Any, version_id: str) -> dict[str, Any] | None:
    if not ObjectId.is_valid(str(version_id or "")):
        try:
            return await db[VERSIONS_COLLECTION].find_one({"_id": str(version_id)})
        except InvalidId:
            return None
    return await db[VERSIONS_COLLECTION].find_one({"_id": ObjectId(version_id)})
