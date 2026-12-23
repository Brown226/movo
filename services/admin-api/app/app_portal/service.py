from __future__ import annotations

from typing import Any

from bson import ObjectId

from app.core.db import get_db
from app.position_roles.constants import USER_ROLE_COLLECTION
from app.system_audit import SystemAuditRepository

from . import repository as repo

OPEN_MODES = {"iframe", "window"}
VISIBILITY_SCOPES = {"all", "scoped"}


def serialize_category(row: dict[str, Any]) -> dict[str, Any]:
    vis = row.get("visibility") if isinstance(row.get("visibility"), dict) else {}
    return {
        "id": str(row["_id"]),
        "name": row.get("name", ""),
        "code": row.get("code", ""),
        "description": row.get("description", ""),
        "icon": row.get("icon", ""),
        "color": row.get("color", ""),
        "displayOrder": int(row.get("display_order") or 0),
        "status": row.get("status") or "active",
        "visibility": {
            "scopeType": vis.get("scopeType") or "all",
            "departmentIds": list(vis.get("departmentIds") or []),
            "roleIds": list(vis.get("roleIds") or []),
        },
        "createdAt": repo.iso_time(row.get("created_at")),
        "updatedAt": repo.iso_time(row.get("updated_at")),
    }


def serialize_app(row: dict[str, Any]) -> dict[str, Any]:
    vis = row.get("visibility") if isinstance(row.get("visibility"), dict) else {}
    return {
        "id": str(row["_id"]),
        "categoryId": row.get("category_id", ""),
        "name": row.get("name", ""),
        "description": row.get("description", ""),
        "icon": row.get("icon", ""),
        "iconUrl": row.get("icon_url", ""),
        "iconColor": row.get("icon_color", ""),
        "url": row.get("url", ""),
        "openMode": row.get("open_mode") or "iframe",
        "displayOrder": int(row.get("display_order") or 0),
        "status": row.get("status") or "active",
        "visibility": {
            "scopeType": vis.get("scopeType") or "all",
            "departmentIds": list(vis.get("departmentIds") or []),
            "roleIds": list(vis.get("roleIds") or []),
        },
        "tags": list(row.get("tags") or []),
        "createdAt": repo.iso_time(row.get("created_at")),
        "updatedAt": repo.iso_time(row.get("updated_at")),
    }


def serialize_public_app(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(row["_id"]),
        "categoryId": row.get("category_id", ""),
        "name": row.get("name", ""),
        "description": row.get("description", ""),
        "icon": row.get("icon", ""),
        "iconUrl": row.get("icon_url", ""),
        "iconColor": row.get("icon_color", ""),
        "url": row.get("url", ""),
        "openMode": row.get("open_mode") or "iframe",
        "tags": list(row.get("tags") or []),
    }


def normalize_visibility(payload: Any) -> dict[str, Any]:
    vis = payload.model_dump() if hasattr(payload, "model_dump") else dict(payload or {})
    scope_type = str(vis.get("scopeType") or "all")
    if scope_type not in VISIBILITY_SCOPES:
        scope_type = "all"
    dept_ids = [str(x).strip() for x in (vis.get("departmentIds") or []) if str(x).strip()]
    role_ids = [str(x).strip() for x in (vis.get("roleIds") or []) if str(x).strip()]
    if not dept_ids and not role_ids:
        scope_type = "all"
    return {
        "scopeType": scope_type,
        "departmentIds": dept_ids,
        "roleIds": role_ids,
    }


async def write_audit(operator: str, main_id: str, action: str, target: str, detail: dict[str, Any]) -> None:
    try:
        await SystemAuditRepository().record_management_operation({
            "main_id": main_id,
            "operator_username": operator,
            "action": action,
            "target_type": "portal_app",
            "target_id": target,
            "detail": detail,
            "created_at": repo.utcnow(),
        })
    except Exception:
        pass


def _safe_oid(value: str) -> Any:
    try:
        return ObjectId(str(value))
    except Exception:
        return value


async def resolve_user_context_from_token(token: str) -> dict[str, Any] | None:
    """Resolve either an admin JWT or an end-user session token to permission context."""
    from app.core.security import decode_access_token
    from app.repositories.org_user_repository import find_account_by_username

    try:
        payload = decode_access_token(token)
        sub = payload.get("sub") or {}
        username = sub.get("username")
        main_id = str(sub.get("main_id") or "")
        session_id = sub.get("session_id")
        if username and main_id and session_id:
            session = await get_db()["admin_sessions"].find_one({"session_id": session_id, "status": "active"})
            if session is not None:
                user = await find_account_by_username(str(username), main_id)
                if user and user.get("status") == "active":
                    return {"main_id": main_id, "user_id": str(user["_id"]), "is_admin": True}
    except Exception:
        pass

    parts = token.split(".")
    if len(parts) == 3 and parts[0] == "u":
        session = await get_db()["end_user_sessions"].find_one({"token_id": parts[1], "status": "active"})
        if session is not None:
            uid = str(session.get("user_id") or "")
            main_id = str(session.get("main_id") or "")
            if uid and main_id:
                end_user = await get_db().end_users.find_one({"_id": _safe_oid(uid)})
                if end_user and end_user.get("status") == "active":
                    return {"main_id": main_id, "user_id": uid, "is_admin": False}
    return None


async def build_user_scopes(main_id: str, user_id: str) -> tuple[list[str], list[str]]:
    db = get_db()
    rels = await db["end_user_org_relations"].find({"main_id": main_id, "user_id": user_id}).to_list(length=50)
    dept_ids = list({str(r["org_id"]) for r in rels if r.get("org_id")})
    user_doc = await db.end_users.find_one({"_id": _safe_oid(user_id)}, {"primary_org_id": 1})
    if user_doc and user_doc.get("primary_org_id"):
        pid = str(user_doc["primary_org_id"])
        if pid not in dept_ids:
            dept_ids.append(pid)

    user_roles = await db[USER_ROLE_COLLECTION].find({"main_id": main_id, "user_id": user_id}).to_list(length=100)
    role_ids = [str(r["role_id"]) for r in user_roles if r.get("role_id")]
    return dept_ids, role_ids


async def build_visible_catalog(rows: list[dict[str, Any]], cats: list[dict[str, Any]]) -> dict[str, Any]:
    grouped: list[dict[str, Any]] = []
    for cat in cats:
        cid = str(cat["_id"])
        apps = [serialize_public_app(r) for r in rows if str(r.get("category_id") or "") == cid]
        if apps:
            citem = serialize_category(cat)
            grouped.append({
                "id": citem["id"],
                "name": citem["name"],
                "description": citem["description"],
                "icon": citem["icon"],
                "color": citem["color"],
                "apps": apps,
            })
    order_map = {str(c["_id"]): int(c.get("display_order") or 0) for c in cats}
    grouped.sort(key=lambda item: (order_map.get(item["id"], 0), item["name"]))
    return {"categories": grouped, "totalApps": sum(len(g["apps"]) for g in grouped)}
