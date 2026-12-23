"""Admin analytics endpoints for the app portal."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import Response

from app.api.deps import get_current_admin_user
from app.app_portal.analytics import export as export_module
from app.app_portal.analytics import repository as repo
from app.app_portal.analytics import service as svc
from app.app_portal.analytics.filters import build_filter

router = APIRouter()


def _main_id(current_user: dict) -> str:
    return str(current_user.get("main_id") or "default")


def _filter(
    current_user: dict,
    start: str,
    end: str,
    category_id: str = "",
    open_mode: str = "all",
    keyword: str = "",
    sort_by: str = "opens",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 10,
    tz_offset: int = -480,
):
    return build_filter(
        main_id=_main_id(current_user),
        start=start,
        end=end,
        category_id=category_id,
        open_mode=open_mode,
        keyword=keyword,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
        tz_offset=tz_offset,
    )


@router.get("/overview")
async def analytics_overview(
    current_user: dict = Depends(get_current_admin_user),
    start: str = Query(..., min_length=4, max_length=40),
    end: str = Query(..., min_length=4, max_length=40),
    categoryId: str = Query(default="", max_length=64),
    openMode: str = Query(default="all", max_length=16),
    tzOffset: int = Query(default=-480),
) -> dict:
    await repo.ensure_indexes()
    f = _filter(current_user, start, end, categoryId, openMode, tz_offset=tzOffset)
    return await svc.get_overview(f)


@router.get("/apps")
async def analytics_apps(
    current_user: dict = Depends(get_current_admin_user),
    start: str = Query(..., min_length=4, max_length=40),
    end: str = Query(..., min_length=4, max_length=40),
    categoryId: str = Query(default="", max_length=64),
    openMode: str = Query(default="all", max_length=16),
    keyword: str = Query(default="", max_length=100),
    sortBy: str = Query(default="opens", max_length=20),
    sortOrder: str = Query(default="desc", max_length=4),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=10, ge=1, le=100),
    tzOffset: int = Query(default=-480),
) -> dict:
    await repo.ensure_indexes()
    f = _filter(current_user, start, end, categoryId, openMode, keyword, sortBy, sortOrder, page, pageSize, tzOffset)
    return await svc.get_app_table(f)


@router.get("/apps/{app_id}")
async def analytics_app_detail(
    app_id: str,
    current_user: dict = Depends(get_current_admin_user),
    start: str = Query(..., min_length=4, max_length=40),
    end: str = Query(..., min_length=4, max_length=40),
    categoryId: str = Query(default="", max_length=64),
    openMode: str = Query(default="all", max_length=16),
    tzOffset: int = Query(default=-480),
) -> dict:
    f = _filter(current_user, start, end, categoryId, openMode, tz_offset=tzOffset)
    return await svc.get_app_detail(f, app_id)


@router.get("/export")
async def analytics_export(
    current_user: dict = Depends(get_current_admin_user),
    accept_language: str | None = Header(default=None),
    start: str = Query(..., min_length=4, max_length=40),
    end: str = Query(..., min_length=4, max_length=40),
    categoryId: str = Query(default="", max_length=64),
    openMode: str = Query(default="all", max_length=16),
    keyword: str = Query(default="", max_length=100),
    sortBy: str = Query(default="opens", max_length=20),
    sortOrder: str = Query(default="desc", max_length=4),
    tzOffset: int = Query(default=-480),
) -> Response:
    f = _filter(current_user, start, end, categoryId, openMode, keyword, sortBy, sortOrder, 1, 100, tzOffset)
    items = await svc.get_export_rows(f)
    data = export_module.workbook_bytes(items, accept_language)
    filename = "app-analytics-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + ".xlsx"
    return Response(
        data,
        media_type=export_module.MIME_TYPE,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )
