from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument

from app.core.db import get_db

CATEGORY_COLLECTION = "portal_app_categories"
APP_COLLECTION = "portal_apps"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def to_oid(value: str) -> ObjectId | None:
    try:
        return ObjectId(str(value))
    except Exception:
        return None


def iso_time(value: Any) -> str:
    if not isinstance(value, datetime):
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


async def ensure_indexes() -> None:
    db = get_db()
    await db[CATEGORY_COLLECTION].create_index(
        [("main_id", 1), ("code", 1)], unique=True, name="portal_cat_main_code"
    )
    await db[CATEGORY_COLLECTION].create_index(
        [("main_id", 1), ("status", 1), ("display_order", 1)], name="portal_cat_main_order"
    )
    await db[APP_COLLECTION].create_index(
        [("main_id", 1), ("category_id", 1), ("status", 1), ("display_order", 1)],
        name="portal_app_cat_order",
    )


# --- Categories ---

async def list_categories(main_id: str, *, include_disabled: bool = True) -> list[dict[str, Any]]:
    query: dict[str, Any] = {"main_id": main_id}
    if not include_disabled:
        query["status"] = "active"
    cursor = get_db()[CATEGORY_COLLECTION].find(query).sort([("display_order", 1), ("created_at", 1)])
    return await cursor.to_list(length=500)


async def find_category(main_id: str, category_id: str) -> dict[str, Any] | None:
    oid = to_oid(category_id)
    if oid is None:
        return None
    return await get_db()[CATEGORY_COLLECTION].find_one({"_id": oid, "main_id": main_id})


async def create_category(main_id: str, doc: dict[str, Any]) -> dict[str, Any]:
    now = utcnow()
    row = {**doc, "main_id": main_id, "created_at": now, "updated_at": now}
    result = await get_db()[CATEGORY_COLLECTION].insert_one(row)
    row["_id"] = result.inserted_id
    return row


async def update_category(main_id: str, category_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
    oid = to_oid(category_id)
    if oid is None:
        return None
    return await get_db()[CATEGORY_COLLECTION].find_one_and_update(
        {"_id": oid, "main_id": main_id},
        {"$set": {**changes, "updated_at": utcnow()}},
        return_document=ReturnDocument.AFTER,
    )


async def delete_category(main_id: str, category_id: str) -> bool:
    oid = to_oid(category_id)
    if oid is None:
        return False
    result = await get_db()[CATEGORY_COLLECTION].delete_one({"_id": oid, "main_id": main_id})
    return result.deleted_count > 0


async def count_category_apps(main_id: str, category_id: str) -> int:
    return await get_db()[APP_COLLECTION].count_documents({"main_id": main_id, "category_id": category_id})


async def next_category_code(main_id: str) -> str:
    count = await get_db()[CATEGORY_COLLECTION].count_documents({"main_id": main_id})
    return f"cat_{count + 1}_{ObjectId()}"[:40]


# --- Apps ---

async def list_apps(main_id: str, *, category_id: str | None = None, status: str | None = None) -> list[dict[str, Any]]:
    query: dict[str, Any] = {"main_id": main_id}
    if category_id:
        query["category_id"] = category_id
    if status:
        query["status"] = status
    cursor = get_db()[APP_COLLECTION].find(query).sort([("display_order", 1), ("created_at", 1)])
    return await cursor.to_list(length=2000)


async def find_app(main_id: str, app_id: str) -> dict[str, Any] | None:
    oid = to_oid(app_id)
    if oid is None:
        return None
    return await get_db()[APP_COLLECTION].find_one({"_id": oid, "main_id": main_id})


async def create_app(main_id: str, doc: dict[str, Any]) -> dict[str, Any]:
    now = utcnow()
    row = {**doc, "main_id": main_id, "created_at": now, "updated_at": now}
    result = await get_db()[APP_COLLECTION].insert_one(row)
    row["_id"] = result.inserted_id
    return row


async def update_app(main_id: str, app_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
    oid = to_oid(app_id)
    if oid is None:
        return None
    return await get_db()[APP_COLLECTION].find_one_and_update(
        {"_id": oid, "main_id": main_id},
        {"$set": {**changes, "updated_at": utcnow()}},
        return_document=ReturnDocument.AFTER,
    )


async def delete_app(main_id: str, app_id: str) -> bool:
    oid = to_oid(app_id)
    if oid is None:
        return False
    result = await get_db()[APP_COLLECTION].delete_one({"_id": oid, "main_id": main_id})
    return result.deleted_count > 0


# --- Visibility resolution ---

async def collect_dept_and_descendant_ids(main_id: str, dept_ids: list[str]) -> set[str]:
    """Return the user's departments together with all their ancestor departments.

    A grant scoped to department X applies to members of X and of any descendant
    of X, so membership checks match against this self-plus-ancestor set.
    """
    if not dept_ids:
        return set()
    departments = await get_db().org_units.find(
        {"main_id": main_id}, {"_id": 1, "parent_id": 1, "path_ids": 1}
    ).to_list(length=5000)
    by_id = {str(d["_id"]): d for d in departments}
    ancestors: set[str] = set()
    for dept_id in dept_ids:
        current = str(dept_id)
        visited: set[str] = set()
        while current and current not in visited:
            visited.add(current)
            ancestors.add(current)
            row = by_id.get(current)
            if not row:
                break
            for path_id in row.get("path_ids") or []:
                ancestors.add(str(path_id))
            current = str(row.get("parent_id") or "")
    return ancestors


async def resolve_visible_apps(
    main_id: str,
    *,
    user_id: str,
    dept_ids: list[str],
    role_ids: list[str],
    is_admin: bool = False,
) -> list[dict[str, Any]]:
    cats = await list_categories(main_id, include_disabled=False)
    cat_map = {str(c["_id"]): c for c in cats}
    apps = await list_apps(main_id, status="active")
    if is_admin:
        return apps

    allowed_depts = await collect_dept_and_descendant_ids(main_id, dept_ids)
    role_set = set(str(r) for r in role_ids)
    visible: list[dict[str, Any]] = []
    for app in apps:
        cat = cat_map.get(str(app.get("category_id") or ""))
        if not cat:
            continue
        # Category scope is an outer gate; app scope can further restrict.
        if not _scope_allows(cat.get("visibility") or {}, allowed_depts, role_set, dept_ids):
            continue
        if not _scope_allows(app.get("visibility") or {}, allowed_depts, role_set, dept_ids):
            continue
        visible.append(app)
    return visible


def _scope_allows(
    visibility: dict[str, Any],
    allowed_depts: set[str],
    role_set: set[str],
    all_user_depts: list[str],
) -> bool:
    scope_type = str(visibility.get("scopeType") or "all")
    if scope_type == "all":
        return True
    allowed_roles = set(str(r) for r in (visibility.get("roleIds") or []))
    if allowed_roles and (allowed_roles & role_set):
        return True
    allowed_dept_list = set(str(d) for d in (visibility.get("departmentIds") or []))
    if allowed_dept_list:
        if (allowed_dept_list & allowed_depts) or (allowed_dept_list & set(all_user_depts)):
            return True
    return False
