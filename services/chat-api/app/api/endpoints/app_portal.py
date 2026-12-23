"""Employee app-portal catalog and usage telemetry endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Header, Query

from app.api.principal import ApiPrincipal, require_end_user_principal
from app.services.portal_client import portal_catalog_client
from app.services.portal_usage import PortalEventsBatchRequest, portal_usage_service

router = APIRouter(dependencies=[Depends(require_end_user_principal)])


@router.get("/app-portal/visible")
async def visible_portal_catalog(
    authorization: str | None = Header(default=None),
    keyword: str = Query(default="", max_length=100),
) -> dict[str, Any]:
    return await portal_catalog_client.fetch_visible_catalog(
        authorization=str(authorization or ""),
        keyword=keyword.strip(),
    )


@router.post("/app-portal/events")
async def report_portal_events(
    payload: PortalEventsBatchRequest,
    principal: ApiPrincipal = Depends(require_end_user_principal),
) -> dict[str, Any]:
    return await portal_usage_service.record_events(principal=principal, events=payload.events)
