"""Admin SMTP settings (mail_settings collection) and test-send endpoint."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import get_current_admin_user
from app.core.db import get_db
from app.repositories.model_repository import decrypt_secret, encrypt_secret
from app.services.mailer import (
    MAIL_SECURITY_MODES,
    MailDeliveryError,
    is_valid_email,
    normalize_email,
    send_email,
)

router = APIRouter()

COLLECTION = "mail_settings"
SecurityMode = Literal["none", "ssl", "starttls"]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _utc_iso(value: Any) -> str:
    if not isinstance(value, datetime):
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


async def ensure_mail_settings_indexes() -> None:
    db = get_db()
    await db[COLLECTION].create_index([("main_id", 1)], unique=True, name="mail_settings_main_unique")


def _main_id(current_user: dict[str, Any]) -> str:
    return str(current_user.get("main_id") or "default")


class MailSettingsPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    host: str = Field(default="", max_length=200)
    port: int = Field(default=25, ge=1, le=65535)
    security: SecurityMode = "none"
    verifyTls: bool = False
    username: str = Field(default="", max_length=200)
    password: str = Field(default="", max_length=512)
    clearPassword: bool = False
    fromEmail: str = Field(default="", max_length=128)
    fromName: str = Field(default="", max_length=100)
    codeTtlSeconds: int = Field(default=600, ge=120, le=3600)


class MailTestPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    toEmail: str = Field(min_length=3, max_length=128)
    settings: MailSettingsPayload | None = None


def _serialize(doc: dict[str, Any] | None) -> dict[str, Any]:
    source = doc or {}
    security = str(source.get("security") or "none")
    return {
        "enabled": source.get("enabled") is True,
        "host": str(source.get("host") or ""),
        "port": int(source.get("port") or 25),
        "security": security if security in MAIL_SECURITY_MODES else "none",
        "verifyTls": bool(source.get("verify_tls", False)),
        "username": str(source.get("username") or ""),
        "passwordConfigured": bool(str(source.get("password_encrypted") or "")),
        "fromEmail": str(source.get("from_email") or ""),
        "fromName": str(source.get("from_name") or ""),
        "codeTtlSeconds": int(source.get("code_ttl_seconds") or 600),
        "updatedAt": _utc_iso(source.get("updated_at")),
        "configured": bool(str(source.get("host") or "").strip() and str(source.get("from_email") or "").strip()),
    }


def _clean_payload(payload: MailSettingsPayload, *, for_enable: bool) -> dict[str, Any]:
    host = payload.host.strip()
    from_email = normalize_email(payload.fromEmail)
    if (payload.enabled or for_enable) and not host:
        raise HTTPException(status_code=400, detail="请填写 SMTP 服务器地址")
    if (payload.enabled or for_enable) and not from_email:
        raise HTTPException(status_code=400, detail="请填写发件人邮箱")
    if from_email and not is_valid_email(from_email):
        raise HTTPException(status_code=400, detail="发件人邮箱格式不正确")
    username = payload.username.strip()
    if username and any(ord(ch) < 32 for ch in username):
        raise HTTPException(status_code=400, detail="SMTP 账号包含非法字符")
    return {
        "enabled": bool(payload.enabled),
        "host": host,
        "port": int(payload.port),
        "security": payload.security,
        "verify_tls": bool(payload.verifyTls),
        "username": username,
        "from_email": from_email,
        "from_name": payload.fromName.strip(),
        "code_ttl_seconds": int(payload.codeTtlSeconds),
    }


def _merge_password_update(existing: dict[str, Any] | None, payload: MailSettingsPayload) -> str:
    if payload.clearPassword:
        return ""
    if payload.password.strip():
        return encrypt_secret(payload.password.strip())
    return str((existing or {}).get("password_encrypted") or "")


async def _load_doc(main_id: str) -> dict[str, Any] | None:
    return await get_db()[COLLECTION].find_one({"main_id": main_id})


@router.get("")
async def get_mail_settings(current_user: dict[str, Any] = Depends(get_current_admin_user)) -> dict[str, Any]:
    return _serialize(await _load_doc(_main_id(current_user)))


@router.put("")
async def put_mail_settings(
    payload: MailSettingsPayload,
    current_user: dict[str, Any] = Depends(get_current_admin_user),
) -> dict[str, Any]:
    main_id = _main_id(current_user)
    fields = _clean_payload(payload, for_enable=False)
    existing = await _load_doc(main_id)
    password_encrypted = _merge_password_update(existing, payload)
    now = _utcnow()
    doc = {
        **fields,
        "password_encrypted": password_encrypted,
        "updated_by": str(current_user.get("username") or ""),
        "updated_at": now,
    }
    await get_db()[COLLECTION].update_one(
        {"main_id": main_id},
        {"$set": doc, "$setOnInsert": {"main_id": main_id, "created_at": now}},
        upsert=True,
    )
    saved = await _load_doc(main_id)
    return _serialize(saved)


def _stored_password(doc: dict[str, Any] | None) -> str:
    enc = str((doc or {}).get("password_encrypted") or "")
    if not enc:
        return ""
    try:
        return decrypt_secret(enc)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail="已保存的 SMTP 密码无法解密，请重新填写密码后保存") from exc


@router.post("/test")
async def test_mail_settings(
    payload: MailTestPayload,
    current_user: dict[str, Any] = Depends(get_current_admin_user),
) -> dict[str, Any]:
    main_id = _main_id(current_user)
    to_email = normalize_email(payload.toEmail)
    if not is_valid_email(to_email):
        raise HTTPException(status_code=400, detail="测试收件邮箱格式不正确")

    existing = await _load_doc(main_id)
    if payload.settings is not None:
        fields = _clean_payload(payload.settings, for_enable=True)
        password = payload.settings.password.strip()
        if not password and not payload.settings.clearPassword:
            password = _stored_password(existing)
        elif payload.settings.clearPassword:
            password = ""
        fields["password"] = password
    else:
        if not existing:
            raise HTTPException(status_code=400, detail="请先保存 SMTP 配置再发送测试邮件")
        fields = _clean_payload(
            MailSettingsPayload(
                enabled=True,
                host=str(existing.get("host") or ""),
                port=int(existing.get("port") or 25),
                security=str(existing.get("security") or "none"),  # type: ignore[arg-type]
                verifyTls=bool(existing.get("verify_tls", False)),
                username=str(existing.get("username") or ""),
                fromEmail=str(existing.get("from_email") or ""),
                fromName=str(existing.get("from_name") or ""),
                codeTtlSeconds=int(existing.get("code_ttl_seconds") or 600),
            ),
            for_enable=True,
        )
        fields["password"] = _stored_password(existing)

    stamp = _utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    text_body = (
        "这是一封来自管理后台「邮件服务 (SMTP)」的测试邮件。\n\n"
        f"发送时间：{stamp}\n"
        f"SMTP 服务器：{fields['host']}:{fields['port']}（加密方式：{fields['security']}）\n"
        f"发件人：{fields['from_name'] or '密码找回服务'} <{fields['from_email']}>\n\n"
        "如果您收到了这封邮件，说明当前 SMTP 配置可以正常投递邮件，密码找回验证码也将通过该通道发送。"
    )
    html_body = (
        "<div style=\"font-family:Arial,'Microsoft YaHei',sans-serif;max-width:560px;margin:0 auto;padding:24px;"
        "border:1px solid #e5e7eb;border-radius:12px;color:#1f2937\">"
        "<h2 style=\"margin:0 0 12px;color:#1d4ed8\">SMTP 邮件测试</h2>"
        "<p>这是一封来自管理后台「邮件服务 (SMTP)」的测试邮件。</p>"
        f"<p style=\"color:#4b5563;font-size:13px;line-height:1.8\">发送时间：{stamp}<br/>"
        f"SMTP 服务器：{fields['host']}:{fields['port']}（加密方式：{fields['security']}）<br/>"
        f"发件人：{fields['from_name'] or '密码找回服务'} &lt;{fields['from_email']}&gt;</p>"
        "<p style=\"color:#059669;font-weight:600\">如果您收到了这封邮件，说明当前 SMTP 配置可以正常投递邮件。</p>"
        "</div>"
    )
    try:
        await send_email(
            fields,
            to_email=to_email,
            subject="【密码找回】SMTP 邮件服务测试",
            text_body=text_body,
            html_body=html_body,
        )
    except MailDeliveryError as exc:
        return {"ok": False, "stage": exc.stage, "message": exc.message}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "stage": "send", "message": f"发送异常：{type(exc).__name__}: {exc}"}
    return {"ok": True, "stage": "ok", "message": f"测试邮件已成功投递到邮件服务器，请到 {to_email} 查收"}


__all__ = ["COLLECTION", "ensure_mail_settings_indexes", "router"]