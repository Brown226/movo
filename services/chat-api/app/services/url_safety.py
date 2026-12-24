"""SSRF protection helpers for user-configured HTTP tool URLs."""
from __future__ import annotations

import asyncio
import ipaddress
import os
from urllib.parse import urlparse

_EXTRA_BLOCKED_NETWORKS = (
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("192.0.0.0/24"),
    ipaddress.ip_network("198.18.0.0/15"),
)


def allowed_private_hosts() -> set[str]:
    raw = os.environ.get("EXTERNAL_TOOL_HTTP_ALLOW_HOSTS", "")
    return {item.strip().lower() for item in raw.split(",") if item.strip()}


def _is_blocked_ip(raw_ip: str) -> bool:
    ip = ipaddress.ip_address(raw_ip)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    ):
        return True
    return any(ip in net for net in _EXTRA_BLOCKED_NETWORKS)


async def validate_public_http_url(url: str, *, allow_hosts: set[str] | None = None) -> str:
    text = str(url or "").strip()
    parsed = urlparse(text)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only http/https URLs are allowed")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise ValueError("URL host is required")
    if parsed.username or parsed.password:
        raise ValueError("Credentials in URL are not allowed")

    allowed = {h.lower() for h in (allow_hosts or set())} | allowed_private_hosts()
    if host in allowed:
        return text

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(host, port, type=0)
    except OSError as exc:
        raise ValueError("URL host could not be resolved") from exc
    if not infos:
        raise ValueError("URL host could not be resolved")
    for info in infos:
        ip_str = str(info[4][0])
        if _is_blocked_ip(ip_str):
            raise ValueError("SSRF target address is not allowed")
    return text
