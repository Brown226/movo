"""Pure-stdlib SMTP mail delivery for intranet mail relays.

Supports anonymous/IP-whitelist relays (empty username/password), plain
port 25 (security="none"), SMTPS (security="ssl") and STARTTLS
(security="starttls"), plus self-signed intranet certificates via
``verify_tls=False``. All network I/O runs in a worker thread so the
FastAPI event loop never blocks.
"""

from __future__ import annotations

import asyncio
import smtplib
import socket
import ssl
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from typing import Any

MAIL_SECURITY_MODES = {"none", "ssl", "starttls"}


class MailDeliveryError(RuntimeError):
    """Structured SMTP failure; ``stage`` tells an admin where it broke."""

    def __init__(self, stage: str, message: str) -> None:
        super().__init__(message)
        self.stage = stage
        self.message = message


def normalize_email(value: str) -> str:
    return str(value or "").strip().lower()


def is_valid_email(value: str) -> bool:
    # Allow intranet short domains such as "user@mail" as well as full domains.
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
                    raise MailDeliveryError("tls", f"STARTTLS 握手失败（自签证书可开启跳过证书校验）：{exc}") from exc
                server.ehlo()
        # Anonymous relay (IP whitelist): only call login when both are present.
        if username and password:
            try:
                server.login(username, password)
            except smtplib.SMTPAuthenticationError as exc:
                raise MailDeliveryError("login", f"SMTP 登录认证失败（请检查发件账号与密码/授权码）：{exc.smtp_code} {exc.smtp_error!r}") from exc
            except smtplib.SMTPException as exc:
                raise MailDeliveryError("login", f"SMTP 登录失败（内网免密中继请将发件账号与密码同时留空）：{exc}") from exc
        try:
            server.send_message(msg, from_addr=from_email, to_addrs=[to_addr])
        except smtplib.SMTPRecipientsRefused as exc:
            raise MailDeliveryError("send", f"收件地址被邮件服务器拒绝：{exc.recipients}") from exc
        except smtplib.SMTPSenderRefused as exc:
            raise MailDeliveryError("send", f"发件人地址被拒绝（请确认发件邮箱 {from_email} 已被服务器允许）：{exc.smtp_code} {exc.smtp_error!r}") from exc
        except smtplib.SMTPDataError as exc:
            raise MailDeliveryError("send", f"邮件内容被服务器拒绝：{exc.smtp_code} {exc.smtp_error!r}") from exc
        except smtplib.SMTPResponseException as exc:
            raise MailDeliveryError("send", f"邮件发送被拒：{exc.smtp_code} {exc.smtp_error!r}") from exc
    except MailDeliveryError:
        raise
    except (socket.gaierror, ConnectionError, TimeoutError, smtplib.SMTPConnectError) as exc:
        raise MailDeliveryError("connect", f"无法连接 SMTP 服务器 {host}:{port}（请检查地址、端口和加密方式）：{exc}") from exc
    except ssl.SSLError as exc:
        raise MailDeliveryError("tls", f"SSL/TLS 证书校验失败（内网自签证书可开启“跳过证书校验”）：{exc}") from exc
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


__all__ = [
    "MAIL_SECURITY_MODES",
    "MailDeliveryError",
    "is_valid_email",
    "normalize_email",
    "send_email",
    "send_email_sync",
]