from __future__ import annotations

from typing import Any

import httpx
from fastapi import HTTPException

from app.core.config import get_settings


class PortalCatalogClient:
    """Fetch the employee-visible app portal catalog from the Admin API."""

    async def fetch_visible_catalog(self, *, authorization: str, keyword: str = "") -> dict[str, Any]:
        settings = get_settings()
        base_url = str(settings.ADMIN_API_BASE_URL or "http://127.0.0.1:8100").rstrip("/")
        params = {"keyword": keyword} if keyword else None
        raw_auth = str(authorization or "").strip()
        bearer = raw_auth if raw_auth.lower().startswith("bearer ") else f"Bearer {raw_auth}"
        headers = {"Authorization": bearer}
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(
                    f"{base_url}/api/app-portal/visible",
                    params=params,
                    headers=headers,
                )
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail="portal_catalog_unavailable") from exc

        if response.status_code == 401:
            raise HTTPException(status_code=401, detail="portal_catalog_unauthorized")
        if response.status_code >= 400:
            raise HTTPException(status_code=502, detail="portal_catalog_upstream_error")
        try:
            payload = response.json()
        except ValueError as exc:
            raise HTTPException(status_code=502, detail="portal_catalog_upstream_error") from exc
        if not isinstance(payload, dict):
            raise HTTPException(status_code=502, detail="portal_catalog_upstream_error")
        return payload


portal_catalog_client = PortalCatalogClient()
