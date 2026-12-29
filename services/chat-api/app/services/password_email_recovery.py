"""Email verification code password recovery for end users (intranet friendly)."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
import re
import secrets
from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId
from fastapi import HTTPException
from pymongo import ReturnDocument

from app.core.config import get_settings
from app.core.end_user_auth import hash_password, verify_password
from app.services.initial_password import SSO_SOURCES, password_allowed
from app.services.mailer import (
    MAIL_SETTINGS_COLLECTION,
    MailDeliveryError,
    build_smtp_runtime_config,
    generate_email_code,
    is_valid_email,
    load_mail_settings,
    mail_config_is_ready,
    mask_email,
    normalize_email,
    send_email,
)
from app.services.self_registration import _resolve_tenant

LOG = logging.getLogger(__name__)

USER_COLLECTION = "end_users"
CHALLENGE_COLLECTION = "password_email_challenges"
USER_SESSION_COLLECTION = "end_user_sessions"
ADMIN_ACCOUNT_COLLECTION = "admin_accounts"
ADMIN_SESSION_COLLECTION = "admin_sessions"

RESEND_COOLDOWN_SECONDS = 60
HOURLY_SEND_LIMIT = 5
MAX_CODE_ATTEMPTS = 5
DEFAULT_TTL_SECONDS = 600


async def ensure_password_email_indexes(db: Any | None = None) -> None:
    from app.core.db import get_db

    database = db if db is not None else get_db()
    await database[CHALLENGE_COLLECTION].create_index(
        [("expires_at", 1)], expireAfterSeconds=0, name="password_email_challenges_ttl",
    )
    await database[CHALLENGE_COLLECTION].create_index(
        [("user_id", 1), ("created_at", -1)], name="password_email_challenges_user_time",
    )


async def is_email_recovery_enabled(db: Any) -> bool:
    try:
        try:
            _main, _org = await _resolve_tenant(db)
        except HTTPException:
            _main = ""
        settings_doc = await load_mail_settings(db, _main)
        if settings_doc is None:
            settings_doc = await db[MAIL_SETTINGS_COLLECTION].find_one({"enabled": True})
        return mail_config_is_ready(settings_doc)
    except Exception:  # noqa: BLE001
        return False


def _code_secret() -> str:
    settings = get_settings()
    return str(
        getattr(settings, "END_USER_AUTH_SECRET", "")
        or getattr(settings, "ASKAI_ADMIN_JWT_SECRET", "")
        or "dev-password-email-code-secret"
    )


def _hash_code(code: str, salt: str) -> str:
    return hmac.new(
        _code_secret().encode("utf-8"),
        f"{salt}:{code.strip()}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _as_utc_naive(value: Any) -> datetime | None:
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is not None:
        return (value - (value.utcoffset() or timedelta(0))).replace(tzinfo=None)
    return value


async def _find_candidates(db: Any, identity: str, main_id: str = "") -> list[dict[str, Any]]:
    raw = str(identity or "").strip()
    if not raw:
        return []
    target_main = main_id
    if not target_main:
        try:
            target_main, _org = await _resolve_tenant(db)
        except HTTPException:
            target_main = ""
    lowered = raw.lower()
    email_regex = re.compile("^" + re.escape(lowered) + "$", re.I)
    query: dict[str, Any] = {
        "status": "active",
        "main_id": {"$nin": [None, "", "default"]},
        "$or": [
            {"login_name": raw},
            {"password_login": lowered},
            {"email": email_regex},
        ],
    }
    if target_main:
        query["main_id"] = target_main
    rows = await db[USER_COLLECTION].find(query).limit(20).to_list(length=20)
    eligible: list[dict[str, Any]] = []
    for row in rows:
        if row.get("source") in SSO_SOURCES and not await password_allowed(db, row["main_id"]):
            continue
        eligible.append(row)
    # Prefer accounts that already hold a password credential (can sign in right now).
    eligible.sort(key=lambda item: (0 if item.get("password_hash") and item.get("password_salt") else 1, str(item["_id"])))
    return eligible


async def _choose_target(db: Any, identity: str, main_id: str = "") -> tuple[dict[str, Any], str]:
    candidates = await _find_candidates(db, identity, main_id)
    if not candidates:
        raise HTTPException(status_code=400, detail="recovery_account_not_found")
    emails: dict[str, dict[str, Any]] = {}
    for row in candidates:
        email = normalize_email(row.get("email") or "")
        if email and is_valid_email(email):
            emails.setdefault(email, row)
    if not emails:
        raise HTTPException(status_code=400, detail="recovery_email_missing")
    if len(emails) > 1:
        # Narrow by exact login_name/password_login when the caller typed a specific account.
        exact = [
            row for row in candidates
            if str(row.get("login_name") or "") == str(identity).strip()
            or str(row.get("password_login") or "") == str(identity).strip().lower()
        ]
        exact_emails = {normalize_email(row.get("email") or "") for row in exact if is_valid_email(str(row.get("email") or ""))}
        if len(exact_emails) == 1:
            chosen_email = next(iter(exact_emails))
            return next(row for row in exact if normalize_email(row.get("email") or "") == chosen_email), chosen_email
        raise HTTPException(status_code=400, detail="recovery_ambiguous_account")
    chosen_email, user = next(iter(emails.items()))
    return user, chosen_email


def _credential_criteria(user: dict[str, Any]) -> dict[str, Any]:
    ph = user.get("password_hash")
    ps = user.get("password_salt")
    return {
        "password_hash": {"$in": [ph]} if ph else {"$in": [None, ""]},
        "password_salt": {"$in": [ps]} if ps else {"$in": [None, ""]},
    }


async def _apply_password_reset(db: Any, user: dict[str, Any], new_password: str) -> None:
    """Rotate credentials and revoke sessions (CAS-guarded, mirrors rotate_verified_password)."""
    now = datetime.utcnow()
    old_credentials = _credential_criteria(user)
    login_name = str(user.get("login_name") or "")
    linked = await db[USER_COLLECTION].find(
        {**({"login_name": login_name} if login_name else {"_id": user["_id"]}), **old_credentials, "status": "active"},
    ).to_list(length=1000)
    ids = list({row["_id"] for row in linked} | {user["_id"]})
    password_hash, password_salt = await asyncio.to_thread(hash_password, new_password)
    update = {
        "$set": {
            "password_hash": password_hash,
            "password_salt": password_salt,
            "updated_at": now,
            "password_change_failures": 0,
            "password_reset_failures": 0,
        },
        "$unset": {"password_change_locked_until": "", "password_reset_locked_until": ""},
    }
    result = await db[USER_COLLECTION].update_one(
        {"_id": user["_id"], "status": "active", **old_credentials}, update,
    )
    if not result.matched_count:
        raise HTTPException(status_code=409, detail="password_change_conflict")
    try:
        await db[USER_COLLECTION].update_many({"_id": {"$in": ids}, **old_credentials}, update)
        if login_name:
            mains = {str(row.get("main_id") or user.get("main_id") or "") for row in linked} | {str(user.get("main_id") or "")}
            await db[ADMIN_ACCOUNT_COLLECTION].update_many(
                {"username": login_name, "main_id": {"$in": list(mains)}, **old_credentials}, update,
            )
    finally:
        user_ids = [str(value) for value in ids]
        await db[USER_SESSION_COLLECTION].update_many(
            {"status": "active", "$or": [{"user_id": {"$in": user_ids}}, {"available_tenants.userId": {"$in": user_ids}}]},
            {"$set": {"status": "revoked", "updated_at": now}},
        )
        if login_name:
            await db[ADMIN_SESSION_COLLECTION].update_many(
                {"username": login_name, "status": "active"},
                {"$set": {"status": "revoked", "updated_at": now}},
            )


def _code_email_content(user: dict[str, Any], code: str, ttl_seconds: int, from_name: str) -> tuple[str, str, str]:
    minutes = max(2, int(ttl_seconds // 60))
    login_label = str(user.get("login_name") or user.get("password_login") or user.get("name") or "")
    service = from_name or "密码找回服务"
    subject = f"【{service}】密码重置验证码"
    text_body = (
        f"您正在找回账号「{login_label}」的登录密码。\n\n"
        f"本次验证码：{code}\n"
        f"有效期：{minutes} 分钟，仅能使用一次。\n\n"
        "请在密码重置页面输入该验证码并设置新密码。请勿将验证码告知他人。\n"
        "如果这不是您本人的操作，请忽略本邮件或联系管理员。"
    )
    html_body = (
        "<div style=\"font-family:Arial,'Microsoft YaHei',sans-serif;max-width:560px;margin:0 auto;padding:28px;"
        "border:1px solid #e5e7eb;border-radius:12px;color:#1f2937\">"
        f"<h2 style=\"margin:0 0 16px;color:#1d4ed8\">{service} · 密码重置验证码</h2>"
        f"<p style=\"margin:0 0 16px\">您正在找回账号 <strong>{login_label}</strong> 的登录密码。</p>"
        f"<div style=\"font-size:32px;font-weight:700;letter-spacing:6px;color:#1d4ed8;background:#eff6ff;"
        f"padding:16px;text-align:center;border-radius:10px;margin-bottom:16px\">{code}</div>"
        f"<p style=\"color:#4b5563;font-size:14px;line-height:1.7\">有效期 <strong>{minutes} 分钟</strong>，仅能使用一次。"
        "请在密码重置页面输入该验证码并设置新密码。请勿将验证码告知他人。</p>"
        "<p style=\"color:#9ca3af;font-size:12px;margin-top:24px\">如果这不是您本人的操作，请忽略本邮件或联系管理员。</p>"
        "</div>"
    )
    return subject, text_body, html_body


async def send_email_reset_code(db: Any, identity: str, *, main_id: str = "") -> dict[str, Any]:
    try:
        target_main, _org = await _resolve_tenant(db)
    except HTTPException:
        target_main = main_id
    settings_doc = await load_mail_settings(db, target_main or main_id)
    if not mail_config_is_ready(settings_doc):
        raise HTTPException(status_code=403, detail="email_recovery_disabled")

    user, email = await _choose_target(db, identity, main_id or target_main)
    user_id = str(user["_id"])
    now = datetime.utcnow()

    latest = await db[CHALLENGE_COLLECTION].find_one(
        {"user_id": user_id}, sort=[("created_at", -1)],
    )
    if latest is not None:
        created_at = _as_utc_naive(latest.get("created_at")) or now
        elapsed = (now - created_at).total_seconds()
        if elapsed < RESEND_COOLDOWN_SECONDS:
            raise HTTPException(status_code=429, detail="email_code_cooldown")
        recent_count = await db[CHALLENGE_COLLECTION].count_documents(
            {"user_id": user_id, "created_at": {"$gte": now - timedelta(hours=1)}},
        )
        if recent_count >= HOURLY_SEND_LIMIT:
            raise HTTPException(status_code=429, detail="email_send_limit")

    # Supersede any previous unused codes so only the newest code is valid.
    await db[CHALLENGE_COLLECTION].update_many(
        {"user_id": user_id, "consumed_at": None},
        {"$set": {"consumed_at": now, "invalidated": "superseded"}},
    )

    ttl_seconds = int((settings_doc or {}).get("code_ttl_seconds") or DEFAULT_TTL_SECONDS)
    ttl_seconds = max(120, min(ttl_seconds, 3600))
    code = generate_email_code()
    salt = secrets.token_hex(16)
    doc = {
        "_id": ObjectId(),
        "main_id": str(user.get("main_id") or target_main),
        "user_id": user_id,
        "email": email,
        "salt": salt,
        "code_hash": _hash_code(code, salt),
        "attempts": 0,
        "expires_at": now + timedelta(seconds=ttl_seconds),
        "consumed_at": None,
        "created_at": now,
    }
    await db[CHALLENGE_COLLECTION].insert_one(doc)

    smtp_config = build_smtp_runtime_config(settings_doc)
    subject, text_body, html_body = _code_email_content(
        user, code, ttl_seconds, str(smtp_config.get("from_name") or ""),
    )
    try:
        await send_email(smtp_config, to_email=email, subject=subject, text_body=text_body, html_body=html_body)
    except MailDeliveryError as exc:
        await db[CHALLENGE_COLLECTION].delete_one({"_id": doc["_id"]})
        LOG.warning("password email code delivery failed stage=%s detail=%s", exc.stage, exc.message)
        raise HTTPException(status_code=503, detail="mail_service_unavailable") from exc
    except Exception as exc:  # noqa: BLE001
        await db[CHALLENGE_COLLECTION].delete_one({"_id": doc["_id"]})
        LOG.warning("password email code delivery error type=%s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="mail_service_unavailable") from exc

    return {
        "sent": True,
        "maskedEmail": mask_email(email),
        "expiresIn": ttl_seconds,
        "resendAfter": RESEND_COOLDOWN_SECONDS,
    }


async def reset_password_by_email_code(
    db: Any,
    identity: str,
    code: str,
    new_password: str,
    *,
    main_id: str = "",
) -> dict[str, Any]:
    if not (10 <= len(new_password or "") <= 128):
        raise HTTPException(status_code=400, detail="password_length_invalid")

    user, _email = await _choose_target(db, identity, main_id)
    user_id = str(user["_id"])
    now = datetime.utcnow()

    latest = await db[CHALLENGE_COLLECTION].find_one(
        {"user_id": user_id, "consumed_at": None}, sort=[("created_at", -1)],
    )
    if latest is None:
        # Distinguish "never issued / already consumed" from "expired" for clear UX.
        expired = await db[CHALLENGE_COLLECTION].find_one(
            {"user_id": user_id, "expires_at": {"$lte": now}}, sort=[("created_at", -1)],
        )
        raise HTTPException(status_code=400, detail="email_code_expired" if expired else "email_code_invalid")

    expires_at = _as_utc_naive(latest.get("expires_at")) or now
    if expires_at <= now:
        raise HTTPException(status_code=400, detail="email_code_expired")
    if int(latest.get("attempts") or 0) >= MAX_CODE_ATTEMPTS:
        raise HTTPException(status_code=400, detail="email_code_attempts_exceeded")

    normalized_code = str(code or "").strip()
    expected = _hash_code(normalized_code, str(latest.get("salt") or ""))
    if not hmac.compare_digest(expected, str(latest.get("code_hash") or "")):
        updated = await db[CHALLENGE_COLLECTION].find_one_and_update(
            {"_id": latest["_id"], "consumed_at": None, "attempts": {"$lt": MAX_CODE_ATTEMPTS}},
            {"$inc": {"attempts": 1}},
            return_document=ReturnDocument.AFTER,
        )
        attempts = int((updated or {}).get("attempts") or MAX_CODE_ATTEMPTS)
        if attempts >= MAX_CODE_ATTEMPTS:
            raise HTTPException(status_code=400, detail="email_code_attempts_exceeded")
        raise HTTPException(status_code=400, detail="email_code_invalid")

    # Check unchanged password before consuming the code so the user can retry with it.
    current_hash = str(user.get("password_hash") or "")
    current_salt = str(user.get("password_salt") or "")
    if current_hash and current_salt and await asyncio.to_thread(
        verify_password, new_password, current_hash, current_salt,
    ):
        raise HTTPException(status_code=400, detail="password_unchanged")

    # Single-use atomic consumption: concurrent/replayed submissions lose here.
    consumed = await db[CHALLENGE_COLLECTION].find_one_and_update(
        {"_id": latest["_id"], "consumed_at": None, "expires_at": {"$gt": now}, "code_hash": expected},
        {"$set": {"consumed_at": now}},
    )
    if consumed is None:
        raise HTTPException(status_code=400, detail="email_code_invalid")

    await _apply_password_reset(db, user, new_password)
    login_name = str(user.get("login_name") or user.get("password_login") or "")
    return {"loginName": login_name}


__all__ = [
    "CHALLENGE_COLLECTION",
    "ensure_password_email_indexes",
    "is_email_recovery_enabled",
    "reset_password_by_email_code",
    "send_email_reset_code",
]