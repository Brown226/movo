"""SMTP mail delivery and mail_settings loading for chat-api.

Shares the ``mail_settings`` Mongo collection with admin-api (which saves
passwords using ``encrypt_secret`` keyed by ASKAI_ADMIN_JWT_SECRET). Pure
stdlib ``smtplib`` so it works in offline intranet deployments without any
extra Python packages.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import logging
import os
import secrets
import smtplib
import socket
import ssl
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from typing import Any

LOG = logging.getLogger(__name__)

MAIL_SETTINGS_COLLECTION = "mail_settings"
MAIL_SECURITY_MODES = {"none", "ssl", "starttls"}


class MailDeliveryError(RuntimeError):
    def __init__(self, stage: str, message: str) -> None:
        super().__init__(message)
        self.stage = stage
        self.message = message


def normalize_email(value: str) -> str:
    return str(value or "").strip().lower()


def is_valid_email(value: str) -> bool:
    email = normalize_email(value)
    if len(email) < 5 or len(email) > 128:
        return False
    local, _, domain = email.partition("@")
    if not local or not domain or "@" in domain:
        return False
    if any(ch in local for ch in " \t\r\n<>(),;:\""):
        return False
    if any(ch in domain for ch in " \t\r\n<>(),;:\""):
        return False
    return all(part and not part.startswith("-") and not part.endswith("-") for part in domain.split("."))


def _decrypt_with_key(value: str, raw_secret: str) -> str:
    key = hashlib.sha256(raw_secret.encode("utf-8")).digest()
    packed = base64.urlsafe_b64decode(value.encode("ascii"))
    nonce, mac, cipher = packed[:16], packed[16:48], packed[48:]
    expected = hmac.new(key, nonce + cipher, hashlib.sha256).digest()
    if not hmac.compare_digest(mac, expected):
        raise ValueError("bad mac")
    stream = bytearray()
    counter = 0
    while len(stream) < len(cipher):
        stream.extend(hmac.new(key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest())
        counter += 1
    plain = bytes(left ^ right for left, right in zip(cipher, stream))
    return plain.decode("utf-8")


def decrypt_smtp_password(value: str) -> str:
    if not value:
        return ""
    from app.llm.configured_models import decrypt_secret

    try:
        return decrypt_secret(value)
    except Exception:  # noqa: BLE001 - fallback to admin-api's key when MODEL_CONFIG_SECRET differs
        raw = os.getenv("ASKAI_ADMIN_JWT_SECRET", "").strip()
        if not raw:
            raise
        return _decrypt_with_key(value, raw)


def mail_config_is_ready(doc: dict[str, Any] | None) -> bool:
    if not doc or doc.get("enabled") is not True:
        return False
    return bool(str(doc.get("host") or "").strip()) and is_valid_email(str(doc.get("from_email") or ""))


def build_smtp_runtime_config(doc: dict[str, Any]) -> dict[str, Any]:
    password_encrypted = str(doc.get("password_encrypted") or "")
    try:
        password = decrypt_smtp_password(password_encrypted)
    except Exception as exc:  # noqa: BLE001
        raise MailDeliveryError("config", "SMTP 密码解密失败（请确认后台与 chat-api 的密钥配置一致或重新保存密码）") from exc
    return {
        "host": str(doc.get("host") or "").strip(),
        "port": int(doc.get("port") or 25),
        "security": str(doc.get("security") or "none").strip().lower(),
        "verify_tls": bool(doc.get("verify_tls", False)),
        "username": str(doc.get("username") or "").strip(),
        "password": password,
        "from_email": normalize_email(str(doc.get("from_email") or "")),
        "from_name": str(doc.get("from_name") or "").strip(),
        "timeout_seconds": int(doc.get("timeout_seconds") or 8),
    }


async def load_mail_settings(db: Any, main_id: str) -> dict[str, Any] | None:
    doc = await db[MAIL_SETTINGS_COLLECTION].find_one({"main_id": main_id})
    if doc is not None:
        return doc
    # Fallback for single-organization deployments where tenant ids differ slightly.
    docs = await db[MAIL_SETTINGS_COLLECTION].find({"enabled": True}).limit(2).to_list(length=2)
    if len(docs) == 1 and docs[0].get("main_id"):
        org = await db["system_bootstrap"].find_one({"_id": "singleton"})
        if not org or str(org.get("main_id") or "") == str(docs[0]["main_id"]):
            return docs[0]
    return None


def _ssl_context(verify_tls: bool) -> ssl.SSLContext:
    context = ssl.create_default_context()
    if not verify_tls:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    return context


def send_email_sync(
    config: dict[str, Any],
    *,
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str | None = None,
) -> None:
    host = str(config.get("host") or "").strip()
    from_email = normalize_email(str(config.get("from_email") or ""))
    to_addr = normalize_email(to_email)
    if not host or not from_email or not to_addr:
        raise MailDeliveryError("config", "SMTP 服务器地址、发件邮箱或收件邮箱为空")

    try:
        port = int(config.get("port") or 25)
    except (TypeError, ValueError) as exc:
        raise MailDeliveryError("config", "SMTP 端口必须是数字") from exc
    if not (1 <= port <= 65535):
        raise MailDeliveryError("config", "SMTP 端口超出范围（1-65535）")

    security = str(config.get("security") or "none").strip().lower()
    if security not in MAIL_SECURITY_MODES:
        raise MailDeliveryError("config", f"不支持的 SMTP 加密方式：{security}")

    try:
        timeout = float(config.get("timeout_seconds") or 8)
    except (TypeError, ValueError):
        timeout = 8.0
    timeout = max(3.0, min(timeout, 30.0))
    verify_tls = bool(config.get("verify_tls", False))
    username = str(config.get("username") or "").strip()
    password = str(config.get("password") or "")
    from_name = str(config.get("from_name") or "").strip()

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((from_name, from_email)) if from_name else from_email
    msg["To"] = to_addr
    msg["Date"] = formatdate(localtime=False)
    msg["Message-ID"] = make_msgid(domain=from_email.rsplit("@", 1)[-1])
    msg.set_content(text_body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    server: smtplib.SMTP | None = None
    try:
        if security == "ssl":
            server = smtplib.SMTP_SSL(host, port, timeout=timeout, context=_ssl_context(verify_tls))
        else:
            server = smtplib.SMTP(host, port, timeout=timeout)
            server.ehlo()
            if security == "starttls":
                try:
                    server.starttls(context=_ssl_context(verify_tls))
                except Exception as exc:  # noqa: BLE001
                    raise MailDeliveryError("tls", f"STARTTLS 握手失败：{exc}") from exc
                server.ehlo()
        if username and password:
            try:
                server.login(username, password)
            except smtplib.SMTPAuthenticationError as exc:
                raise MailDeliveryError("login", f"SMTP 登录认证失败：{exc.smtp_code}") from exc
            except smtplib.SMTPException as exc:
                raise MailDeliveryError("login", f"SMTP 登录失败：{exc}") from exc
        try:
            server.send_message(msg, from_addr=from_email, to_addrs=[to_addr])
        except smtplib.SMTPRecipientsRefused as exc:
            raise MailDeliveryError("send", f"收件地址被邮件服务器拒绝：{exc.recipients}") from exc
        except smtplib.SMTPSenderRefused as exc:
            raise MailDeliveryError("send", f"发件人地址被拒绝：{exc.smtp_code}") from exc
        except (smtplib.SMTPDataError, smtplib.SMTPResponseException) as exc:
            raise MailDeliveryError("send", f"邮件内容被服务器拒绝：{exc.smtp_code}") from exc
    except MailDeliveryError:
        raise
    except (socket.gaierror, ConnectionError, TimeoutError, smtplib.SMTPConnectError) as exc:
        raise MailDeliveryError("connect", f"无法连接 SMTP 服务器 {host}:{port}：{exc}") from exc
    except ssl.SSLError as exc:
        raise MailDeliveryError("tls", f"SSL/TLS 证书校验失败：{exc}") from exc
    except OSError as exc:
        raise MailDeliveryError("connect", f"连接 SMTP 网络异常 {host}:{port}：{exc}") from exc
    except smtplib.SMTPException as exc:
        raise MailDeliveryError("send", f"SMTP 协议异常：{exc}") from exc
    finally:
        if server is not None:
            try:
                server.quit()
            except Exception:  # noqa: BLE001
                try:
                    server.close()
                except Exception:  # noqa: BLE001
                    pass


async def send_email(
    config: dict[str, Any],
    *,
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str | None = None,
) -> None:
    timeout = float(config.get("timeout_seconds") or 8) + 5.0
    try:
        await asyncio.wait_for(
            asyncio.to_thread(
                send_email_sync,
                config,
                to_email=to_email,
                subject=subject,
                text_body=text_body,
                html_body=html_body,
            ),
            timeout=timeout,
        )
    except asyncio.TimeoutError as exc:
        raise MailDeliveryError("connect", "SMTP 邮件发送超时（邮件服务器无响应）") from exc


def mask_email(email: str) -> str:
    """Return a readable masked form, e.g. ``t***d@example.com``."""
    normalized = normalize_email(email)
    local, sep, domain = normalized.partition("@")
    if not sep:
        return "***"
    if len(local) <= 1:
        masked_local = local + "***"
    elif len(local) == 2:
        masked_local = local[0] + "***"
    else:
        masked_local = local[0] + "***" + local[-1]
    return f"{masked_local}@{domain}"


def generate_email_code() -> str:
    return f"{secrets.randbelow(900000) + 100000}"


__all__ = [
    "MAIL_SECURITY_MODES",
    "MAIL_SETTINGS_COLLECTION",
    "MailDeliveryError",
    "build_smtp_runtime_config",
    "decrypt_smtp_password",
    "generate_email_code",
    "is_valid_email",
    "load_mail_settings",
    "mail_config_is_ready",
    "mask_email",
    "normalize_email",
    "send_email",
    "send_email_sync",
]