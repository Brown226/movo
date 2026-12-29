"""Self-service end-user registration integrated with end_users, departments, and roles."""
from __future__ import annotations

import asyncio
import re
from datetime import datetime
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError

from app.core.end_user_auth import hash_password
from app.services.mailer import is_valid_email
from app.services.security_questions import build_security_question_docs

LOGIN_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_.-]{3,64}$")
DEFAULT_MEMBER_SYSTEM_KEY = "default_member"
DEFAULT_MEMBER_NAME = "普通员工"
DEFAULT_MEMBER_CAPABILITIES = {
    "content_generation": True,
    "image_generation": True,
    "code_generation": True,
    "browser_automation": False,
    "internal_knowledge": True,
}


async def _resolve_tenant(db: Any) -> tuple[str, str]:
    """Resolve the deployment's organization main_id and org_name from bootstrap state."""
    bootstrap = await db["system_bootstrap"].find_one({"_id": "singleton"})
    if bootstrap is not None and bootstrap.get("completed") is False:
        raise HTTPException(status_code=409, detail="setup_incomplete")
    main_id = str((bootstrap or {}).get("main_id") or "").strip()
    org_name = str((bootstrap or {}).get("org_name") or "").strip()
    if main_id and main_id != "default":
        return main_id, org_name or main_id
    org = await db["organizations"].find_one({"main_id": {"$nin": [None, "", "default"]}})
    if org is not None:
        main_id = str(org.get("main_id") or "").strip()
        org_name = str(org.get("org_name") or "").strip() or main_id
        return main_id, org_name
    admin_row = await db["admin_accounts"].find_one({"main_id": {"$nin": [None, "", "default"]}, "status": "active"})
    if admin_row is not None:
        main_id = str(admin_row.get("main_id") or "").strip()
        org_name = str(admin_row.get("org_name") or "").strip() or main_id
        return main_id, org_name
    raise HTTPException(status_code=409, detail="tenant_unavailable")


async def _resolve_department_id(db: Any, main_id: str, department_id: str = "") -> str:
    requested = str(department_id or "").strip()
    if requested:
        try:
            oid = ObjectId(requested)
        except InvalidId as exc:
            raise HTTPException(status_code=400, detail="department_invalid") from exc
        dept = await db["org_units"].find_one({"_id": oid, "main_id": main_id, "status": "active"})
        if dept is None:
            raise HTTPException(status_code=400, detail="department_invalid")
        return str(dept["_id"])
    dept = await db["org_units"].find_one({"main_id": main_id, "code": "root", "status": "active"})
    if dept is None:
        dept = await db["org_units"].find_one({"main_id": main_id, "status": "active"})
    if dept is None:
        raise HTTPException(status_code=409, detail="department_unavailable")
    return str(dept["_id"])


async def list_public_departments(db: Any) -> list[dict[str, Any]]:
    """Return the active department tree flattened in display order for registration."""
    main_id, _ = await _resolve_tenant(db)
    cursor = db["org_units"].find({"main_id": main_id, "status": "active"}).sort("created_at", 1)
    rows = await cursor.to_list(length=None)
    by_id: dict[str, dict[str, Any]] = {str(row["_id"]): row for row in rows}
    children: dict[str | None, list[dict[str, Any]]] = {}
    for row in rows:
        parent_id = str(row.get("parent_id") or "")
        key: str | None = parent_id if parent_id in by_id and parent_id != str(row["_id"]) else None
        children.setdefault(key, []).append(row)

    ordered: list[dict[str, Any]] = []
    seen: set[str] = set()

    def walk(node: dict[str, Any], depth: int, branch: str, ancestors: list[str]) -> None:
        node_id = str(node["_id"])
        if node_id in seen:
            return
        seen.add(node_id)
        name = str(node.get("name") or "")
        path = [*ancestors, name]
        effective_branch = name if depth <= 1 else branch
        ordered.append(
            {
                "id": node_id,
                "name": name,
                "depth": depth,
                "branch": effective_branch,
                "path": path,
            }
        )
        for child in children.get(node_id, []):
            walk(child, depth + 1, effective_branch, path)

    for root_node in children.get(None, []):
        walk(root_node, 0, "", [])
    return ordered


async def _ensure_default_member_role_id(db: Any, main_id: str) -> str:
    """Reuse an existing member role or create one that admin can later edit."""
    role = await db["position_roles"].find_one({"main_id": main_id, "system_key": DEFAULT_MEMBER_SYSTEM_KEY})
    if role is not None and role.get("status") == "active":
        return str(role["_id"])
    by_name = await db["position_roles"].find_one({"main_id": main_id, "name": DEFAULT_MEMBER_NAME, "status": "active"})
    if by_name is not None:
        return str(by_name["_id"])
    if role is None:
        now = datetime.utcnow()
        role_doc = {
            "_id": f"system:{main_id}:{DEFAULT_MEMBER_SYSTEM_KEY}",
            "main_id": main_id,
            "system_key": DEFAULT_MEMBER_SYSTEM_KEY,
            "name": DEFAULT_MEMBER_NAME,
            "description": "自助注册成员默认岗位角色，可在管理后台调整能力范围。",
            "status": "active",
            "protected": False,
            "capabilities": dict(DEFAULT_MEMBER_CAPABILITIES),
            "tool_access_mode": "all",
            "tool_ids": [],
            "skill_access_mode": "all",
            "skill_ids": [],
            "created_at": now,
            "updated_at": now,
        }
        try:
            await db["position_roles"].insert_one(role_doc)
            return role_doc["_id"]
        except DuplicateKeyError:
            retry = await db["position_roles"].find_one({"main_id": main_id, "system_key": DEFAULT_MEMBER_SYSTEM_KEY})
            if retry is not None:
                return str(retry["_id"])
            raise HTTPException(status_code=409, detail="role_unavailable")
    raise HTTPException(status_code=409, detail="role_unavailable")


async def register_end_user(
    db: Any,
    *,
    name: str,
    login_name: str,
    password: str,
    security_questions: list[dict[str, str]] | None = None,
    email: str = "",
    mobile: str = "",
    department_id: str = "",
) -> dict[str, str]:
    """Create an active end user in end_users with department, role, credentials, and security questions."""
    display_name = str(name or "").strip()
    normalized_login = str(login_name or "").strip()
    normalized_email = str(email or "").strip().lower()
    normalized_mobile = str(mobile or "").strip()

    if not display_name:
        raise HTTPException(status_code=400, detail="name_required")
    if not LOGIN_NAME_PATTERN.fullmatch(normalized_login):
        raise HTTPException(status_code=400, detail="login_name_invalid")
    if not 10 <= len(password or "") <= 128:
        raise HTTPException(status_code=400, detail="password_length_invalid")
    # 与登录页公开开关一致：邮件服务已启用则邮箱必填、密保可选；未启用则密保必填、邮箱选填。
    # 延迟 import 避免与 password_email_recovery 循环依赖。
    from app.services.password_email_recovery import is_email_recovery_enabled

    email_enabled = await is_email_recovery_enabled(db)
    if email_enabled and not security_questions:
        question_docs: list[dict[str, str]] = []
    else:
        try:
            question_docs = await asyncio.to_thread(build_security_question_docs, security_questions or [])
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    main_id, org_name = await _resolve_tenant(db)
    duplicate = await db["end_users"].find_one({"main_id": main_id, "login_name": normalized_login}, {"_id": 1})
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="login_name_taken")
    reserved_admin = await db["admin_accounts"].find_one(
        {"main_id": main_id, "username": normalized_login, "status": "active"}, {"_id": 1}
    )
    if reserved_admin is not None:
        raise HTTPException(status_code=409, detail="login_name_reserved")
    if not normalized_email:
        if email_enabled:
            raise HTTPException(status_code=400, detail="email_required")
    else:
        if not is_valid_email(normalized_email):
            raise HTTPException(status_code=400, detail="email_invalid")
        email_owner = await db["end_users"].find_one(
            {"main_id": main_id, "email": re.compile("^" + re.escape(normalized_email) + "$", re.I)}, {"_id": 1},
        )
        if email_owner is not None:
            raise HTTPException(status_code=409, detail="email_taken")

    primary_department_id = await _resolve_department_id(db, main_id, department_id)
    role_id = await _ensure_default_member_role_id(db, main_id)
    password_hash, password_salt = await asyncio.to_thread(hash_password, password)
    now = datetime.utcnow()
    user_doc = {
        "main_id": main_id,
        "org_name": org_name,
        "space_type": "personal" if org_name == "个人空间" else "enterprise",
        "name": display_name,
        "mobile": normalized_mobile,
        "email": normalized_email,
        "employee_no": "",
        "status": "active",
        "source": "local",
        "source_user_id": "",
        "primary_org_id": primary_department_id,
        "login_name": normalized_login,
        "password_hash": password_hash,
        "password_salt": password_salt,
        "security_questions": question_docs,
        "security_questions_updated_at": now if question_docs else None,
        "password_reset_failures": 0,
        "created_at": now,
        "updated_at": now,
    }
    try:
        result = await db["end_users"].insert_one(user_doc)
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=409, detail="login_name_taken") from exc

    user_id = str(result.inserted_id)
    try:
        await db["end_user_org_relations"].insert_one(
            {
                "main_id": main_id,
                "user_id": user_id,
                "org_id": primary_department_id,
                "is_primary": True,
                "created_at": now,
                "updated_at": now,
            }
        )
        await db["end_user_position_roles"].insert_one(
            {
                "main_id": main_id,
                "user_id": user_id,
                "role_id": role_id,
                "is_primary": True,
                "created_by": "self_register",
                "updated_by": "self_register",
                "created_at": now,
                "updated_at": now,
            }
        )
    except Exception:
        # Roll back the orphaned account if relations cannot be persisted.
        await db["end_users"].delete_one({"_id": result.inserted_id})
        await db["end_user_org_relations"].delete_many({"main_id": main_id, "user_id": user_id})
        await db["end_user_position_roles"].delete_many({"main_id": main_id, "user_id": user_id})
        raise

    return {"loginName": normalized_login, "mainId": main_id, "userId": user_id, "orgName": org_name}
