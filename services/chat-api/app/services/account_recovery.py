"""Security-question password recovery and self-service security question management."""
from __future__ import annotations

import asyncio
import hashlib
from datetime import datetime, timedelta
from typing import Any

from app.services.self_registration import _resolve_tenant

from fastapi import HTTPException
from pymongo import ReturnDocument

from app.core.end_user_auth import hash_password, verify_password
from app.services.security_questions import build_security_question_docs, verify_security_answers

USER_COLLECTION = "end_users"
USER_SESSION_COLLECTION = "end_user_sessions"
ADMIN_ACCOUNT_COLLECTION = "admin_accounts"
ADMIN_SESSION_COLLECTION = "admin_sessions"

MAX_SECURITY_ATTEMPTS = 5
SECURITY_LOCK_MINUTES = 10


def _as_utc_naive(value: Any) -> datetime | None:
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is not None:
        return (value - (value.utcoffset() or timedelta(0))).replace(tzinfo=None)
    return value


async def find_recovery_candidate(db: Any, username: str) -> dict[str, Any] | None:
    """Find an active end user by login name or email; prefer one with security questions set."""
    identity = str(username or "").strip()
    if not identity:
        return None
    query = {
        "status": "active",
        "main_id": {"$nin": [None, "", "default"]},
        "$or": [{"login_name": identity}, {"email": identity.lower()}],
    }
    rows = await db[USER_COLLECTION].find(query).to_list(length=20)
    for row in rows:
        if row.get("security_questions"):
            return row
    return rows[0] if rows else None


_DECOY_QUESTIONS = (
    "您的小学名称是？",
    "您的出生地是？",
    "您第一只宠物的名字是？",
    "您少年时期最好的朋友叫什么？",
    "您最喜欢的食物是什么？",
    "您就读的大学名称是？",
    "您第一次旅行的城市是哪里？",
    "您就读过的第一所中学名称是？",
)


def _decoy_questions(identity: str) -> list[str]:
    seed = int(hashlib.sha256(identity.strip().lower().encode("utf-8")).hexdigest()[:16], 16)
    first = seed % len(_DECOY_QUESTIONS)
    second = (first + 1 + (seed >> 8) % (len(_DECOY_QUESTIONS) - 1)) % len(_DECOY_QUESTIONS)
    return [_DECOY_QUESTIONS[first], _DECOY_QUESTIONS[second]]


async def fetch_recovery_questions(db: Any, username: str) -> dict[str, Any]:
    """Return questions without revealing whether the account exists or its PII."""
    identity = str(username or "").strip()
    user = await find_recovery_candidate(db, identity)
    if user is not None:
        questions = [str(item.get("question") or "") for item in list(user.get("security_questions") or []) if item.get("question")]
        if questions:
            return {
                "loginName": str(user.get("login_name") or identity),
                "mainId": str(user.get("main_id") or ""),
                "name": "",
                "orgName": "",
                "questions": questions,
            }
    decoy_login = str(user.get("login_name") or identity) if user is not None else identity
    return {
        "loginName": decoy_login,
        "mainId": "",
        "name": "",
        "orgName": "",
        "questions": _decoy_questions(identity),
    }


async def find_reset_target_user(db: Any, login_name: str, main_id: str = "") -> dict[str, Any] | None:
    """Resolve reset target strictly inside one tenant to prevent cross-tenant resets."""
    identity = str(login_name or "").strip()
    if not identity:
        return None
    target_main = str(main_id or "").strip()
    if not target_main:
        try:
            target_main, _org_name = await _resolve_tenant(db)
        except HTTPException:
            return None
    query: dict[str, Any] = {
        "main_id": target_main,
        "status": "active",
        "$or": [{"login_name": identity}, {"email": identity.lower()}],
    }
    rows = await db[USER_COLLECTION].find(query).to_list(length=5)
    return rows[0] if rows else None


async def reset_password_with_security_answers(
    db: Any,
    user: dict[str, Any],
    answers: list[str],
    new_password: str,
) -> None:
    """Reset password after verifying at least one security answer; revoke active sessions."""
    now = datetime.utcnow()
    questions = list(user.get("security_questions") or [])
    locked_until = _as_utc_naive(user.get("password_reset_locked_until"))
    if locked_until and locked_until > now:
        raise HTTPException(status_code=429, detail="security_recovery_locked")
    if not questions:
        await asyncio.to_thread(verify_password, "dummy-password-check", user.get("password_hash") or "x" * 32, user.get("password_salt") or "00" * 16)
        raise HTTPException(status_code=400, detail="invalid_recovery_credentials")

    matched = await verify_security_answers(user, answers)
    if not matched:
        updated = await db[USER_COLLECTION].find_one_and_update(
            {"_id": user["_id"]},
            {"$inc": {"password_reset_failures": 1}},
            return_document=ReturnDocument.AFTER,
        )
        failures = int((updated or {}).get("password_reset_failures") or 0)
        if failures >= MAX_SECURITY_ATTEMPTS:
            await db[USER_COLLECTION].update_one(
                {"_id": user["_id"]},
                {
                    "$set": {
                        "password_reset_locked_until": now + timedelta(minutes=SECURITY_LOCK_MINUTES),
                        "password_reset_failures": 0,
                        "updated_at": now,
                    }
                },
            )
            raise HTTPException(status_code=429, detail="security_recovery_locked")
        raise HTTPException(status_code=400, detail="invalid_recovery_credentials")

    old_credentials = {"password_hash": user.get("password_hash") or "", "password_salt": user.get("password_salt") or ""}
    identity = {"login_name": user["login_name"]} if user.get("login_name") else {"_id": user["_id"]}
    linked = await db[USER_COLLECTION].find({**identity, **old_credentials, "status": "active"}).to_list(length=1000)
    ids = list({row["_id"] for row in linked} | {user["_id"]})
    password_hash, password_salt = await asyncio.to_thread(hash_password, new_password)
    update = {
        "$set": {
            "password_hash": password_hash,
            "password_salt": password_salt,
            "updated_at": now,
            "password_reset_failures": 0,
        },
        "$unset": {"password_reset_locked_until": ""},
    }
    result = await db[USER_COLLECTION].update_one({"_id": user["_id"], **old_credentials}, update)
    if not result.matched_count:
        raise HTTPException(status_code=409, detail="password_change_conflict")
    try:
        await db[USER_COLLECTION].update_many({"_id": {"$in": ids}, "main_id": user.get("main_id"), **old_credentials}, update)
        if user.get("login_name"):
            await db[ADMIN_ACCOUNT_COLLECTION].update_many(
                {
                    "username": user["login_name"],
                    "main_id": user.get("main_id"),
                    **old_credentials,
                },
                update,
            )
    finally:
        user_ids = [str(value) for value in ids]
        await db[USER_SESSION_COLLECTION].update_many(
            {"status": "active", "$or": [{"user_id": {"$in": user_ids}}, {"available_tenants.userId": {"$in": user_ids}}]},
            {"$set": {"status": "revoked", "updated_at": now}},
        )
        admin_doc = None
        if user.get("login_name"):
            admin_doc = await db[ADMIN_ACCOUNT_COLLECTION].find_one(
                {"username": user["login_name"], "main_id": user.get("main_id")}, {"_id": 1},
            )
        admin_session_filter: dict[str, Any] = {"username": user["login_name"], "status": "active", "main_id": user.get("main_id")}
        if admin_doc is not None:
            await db[ADMIN_SESSION_COLLECTION].update_many(
                admin_session_filter,
                {"$set": {"status": "revoked", "updated_at": now}},
            )


async def get_security_questions_status(user: dict[str, Any]) -> dict[str, Any]:
    stored = list(user.get("security_questions") or [])
    return {
        "configured": bool(stored),
        "questions": [str(item.get("question") or "") for item in stored if item.get("question")],
    }


async def update_security_questions_for_user(
    db: Any,
    user: dict[str, Any],
    current_password: str,
    security_questions: list[dict[str, str]],
) -> None:
    """Set or rotate security questions after verifying the current password."""
    if user.get("password_hash") and user.get("password_salt"):
        valid = await asyncio.to_thread(verify_password, current_password, user["password_hash"], user["password_salt"])
        if not valid:
            raise HTTPException(status_code=400, detail="current_password_incorrect")
    try:
        docs = await asyncio.to_thread(build_security_question_docs, security_questions)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    now = datetime.utcnow()
    await db[USER_COLLECTION].update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "security_questions": docs,
                "security_questions_updated_at": now,
                "updated_at": now,
                "password_reset_failures": 0,
            },
            "$unset": {"password_reset_locked_until": ""},
        },
    )
