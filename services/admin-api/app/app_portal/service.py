from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import os
from pathlib import Path
from typing import Any

from bson import ObjectId
from fastapi import HTTPException

from app.core.db import get_db
from app.position_roles.constants import POSITION_ROLE_COLLECTION, USER_ROLE_COLLECTION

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
        "displayOrder": int(row.get("display_order") or 0),
        "tags": list(row.get("tags") or []),
    }


def normalize_visibility(payload: Any) -> dict[str, Any]:
    vis = payload.model_dump() if hasattr(payload, "model_dump") else dict(payload or {})
    scope_type = str(vis.get("scopeType") or "all")
    if scope_type not in VISIBILITY_SCOPES:
        scope_type = "all"
    dept_ids = [str(x).strip() for x in (vis.get("departmentIds") or []) if str(x).strip()]
    role_ids = [str(x).strip() for x in (vis.get("roleIds") or []) if str(x).strip()]
    if scope_type == "scoped" and not dept_ids and not role_ids:
        raise HTTPException(status_code=400, detail="指定可见范围时，请至少选择一个部门或岗位角色")
    return {
        "scopeType": scope_type,
        "departmentIds": dept_ids,
        "roleIds": role_ids,
    }


def _end_user_auth_secret() -> str:
    secret = str(os.getenv("END_USER_AUTH_SECRET") or os.getenv("ASKAI_ADMIN_END_USER_AUTH_SECRET") or "").strip()
    if secret:
        return secret
    secret_file = Path(os.getenv("ASKAI_RUNTIME_SECRETS_FILE") or "/run/askai-secrets/runtime.env")
    try:
        for line in secret_file.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and key == "END_USER_AUTH_SECRET":
                return value.strip().strip('"').strip("'")
    except OSError:
        pass
    return ""


def _verify_end_user_token(token: str) -> str | None:
    parts = token.split(".")
    secret = _end_user_auth_secret()
    if len(parts) != 3 or parts[0] != "u" or not secret:
        return None
    token_id, signature = parts[1], parts[2]
    expected = hmac.new(secret.encode("utf-8"), token_id.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return None
    return token_id


def _session_not_expired(value: Any) -> bool:
    if not isinstance(value, datetime):
        return False
    expires_at = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    return expires_at > datetime.now(timezone.utc)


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
            if session is not None and _session_not_expired(session.get("expires_at")):
                user = await find_account_by_username(str(username), main_id)
                if user and user.get("status") == "active":
                    return {"main_id": main_id, "user_id": str(user["_id"]), "is_admin": True}
    except Exception:
        pass

    token_id = _verify_end_user_token(token)
    if token_id:
        session = await get_db()["end_user_sessions"].find_one({"token_id": token_id, "status": "active"})
        if session is not None and _session_not_expired(session.get("expires_at")):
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
    role_ids = list({str(r["role_id"]) for r in user_roles if r.get("role_id")})
    if role_ids:
        active_rows = await db[POSITION_ROLE_COLLECTION].find(
            {"main_id": main_id, "_id": {"$in": role_ids}, "status": "active"}, {"_id": 1}
        ).to_list(length=len(role_ids))
        active_ids = {str(r["_id"]) for r in active_rows}
        role_ids = [rid for rid in role_ids if rid in active_ids]
    return dept_ids, role_ids


def filter_apps_by_keyword(rows: list[dict[str, Any]], keyword: str) -> list[dict[str, Any]]:
    term = str(keyword or "").strip().lower()
    if not term:
        return rows
    matched: list[dict[str, Any]] = []
    for row in rows:
        haystack = [
            str(row.get("name") or ""),
            str(row.get("description") or ""),
            *(str(tag or "") for tag in (row.get("tags") or [])),
        ]
        if any(term in item.lower() for item in haystack):
            matched.append(row)
    return matched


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
                "displayOrder": int(cat.get("display_order") or 0),
                "apps": apps,
            })
    order_map = {str(c["_id"]): int(c.get("display_order") or 0) for c in cats}
    grouped.sort(key=lambda item: (order_map.get(item["id"], 0), item["name"]))
    return {"categories": grouped, "totalApps": sum(len(g["apps"]) for g in grouped)}
