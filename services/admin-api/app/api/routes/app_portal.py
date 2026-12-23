from __future__ import annotations

import re
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.api.deps import get_current_admin_user
from app.app_portal import repository as repo
from app.app_portal import service as svc

router = APIRouter()


class VisibilityPayload(BaseModel):
    scopeType: Literal["all", "scoped"] = "all"
    departmentIds: list[str] = Field(default_factory=list)
    roleIds: list[str] = Field(default_factory=list)


class CategoryPayload(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    description: str = Field(default="", max_length=300)
    icon: str = Field(default="grid", max_length=60)
    color: str = Field(default="", max_length=30)
    displayOrder: int = Field(default=0, ge=0, le=999999)
    status: Literal["active", "disabled"] = "active"
    visibility: VisibilityPayload = Field(default_factory=VisibilityPayload)


class AppPayload(BaseModel):
    categoryId: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=500)
    icon: str = Field(default="apps", max_length=60)
    iconUrl: str = Field(default="", max_length=500)
    iconColor: str = Field(default="", max_length=30)
    url: str = Field(min_length=1, max_length=1000)
    openMode: Literal["iframe", "window"] = "iframe"
    displayOrder: int = Field(default=0, ge=0, le=999999)
    status: Literal["active", "disabled"] = "active"
    visibility: VisibilityPayload = Field(default_factory=VisibilityPayload)
    tags: list[str] = Field(default_factory=list, max_length=10)


def _main_id(current_user: dict[str, Any]) -> str:
    return str(current_user.get("main_id") or "default")


def _actor(current_user: dict[str, Any]) -> str:
    return str(current_user.get("username") or "admin")


def _validate_url(raw: str) -> str:
    url = raw.strip()
    if not re.match(r"^(https?://|/)", url, re.IGNORECASE):
        raise HTTPException(status_code=400, detail="访问地址需以 http:// 或 https:// 开头，或以 / 开头的站内路径")
    return url


# --- Management endpoints ---

@router.get("/categories")
async def list_categories(current_user: dict = Depends(get_current_admin_user)) -> dict[str, Any]:
    rows = await repo.list_categories(_main_id(current_user))
    app_counts: dict[str, int] = {}
    all_apps = await repo.list_apps(_main_id(current_user))
    for item in all_apps:
        cid = str(item.get("category_id") or "")
        app_counts[cid] = app_counts.get(cid, 0) + 1
    items = [{**svc.serialize_category(r), "appCount": app_counts.get(str(r["_id"]), 0)} for r in rows]
    return {"items": items}


@router.post("/categories", status_code=status.HTTP_201_CREATED)
async def create_category(payload: CategoryPayload, current_user: dict = Depends(get_current_admin_user)) -> dict[str, Any]:
    main_id = _main_id(current_user)
    vis = svc.normalize_visibility(payload.visibility)
    doc = {
        "code": await repo.next_category_code(main_id),
        "name": payload.name.strip(),
        "description": payload.description.strip(),
        "icon": payload.icon.strip() or "grid",
        "color": payload.color.strip(),
        "display_order": payload.displayOrder,
        "status": payload.status,
        "visibility": vis,
    }
    row = await repo.create_category(main_id, doc)
    await svc.write_audit(_actor(current_user), main_id, "create", str(row["_id"]), {"kind": "category", "name": doc["name"]})
    return {**svc.serialize_category(row), "appCount": 0}


@router.put("/categories/{category_id}")
async def update_category(category_id: str, payload: CategoryPayload, current_user: dict = Depends(get_current_admin_user)) -> dict[str, Any]:
    main_id = _main_id(current_user)
    doc = {
        "name": payload.name.strip(),
        "description": payload.description.strip(),
        "icon": payload.icon.strip() or "grid",
        "color": payload.color.strip(),
        "display_order": payload.displayOrder,
        "status": payload.status,
        "visibility": svc.normalize_visibility(payload.visibility),
    }
    row = await repo.update_category(main_id, category_id, doc)
    if row is None:
        raise HTTPException(status_code=404, detail="分类不存在")
    await svc.write_audit(_actor(current_user), main_id, "update", category_id, {"kind": "category", "name": doc["name"]})
    count = await repo.count_category_apps(main_id, category_id)
    return {**svc.serialize_category(row), "appCount": count}


@router.delete("/categories/{category_id}")
async def delete_category(category_id: str, current_user: dict = Depends(get_current_admin_user)) -> dict[str, bool]:
    main_id = _main_id(current_user)
    count = await repo.count_category_apps(main_id, category_id)
    if count > 0:
        raise HTTPException(status_code=409, detail=f"该分类下还有 {count} 个应用，请先移除或调整应用分类")
    ok = await repo.delete_category(main_id, category_id)
    if not ok:
        raise HTTPException(status_code=404, detail="分类不存在")
    await svc.write_audit(_actor(current_user), main_id, "delete", category_id, {"kind": "category"})
    return {"success": True}


@router.get("/apps")
async def list_apps(
    categoryId: str = Query(default="", max_length=64),
    statusFilter: str = Query(default="", max_length=20),
    keyword: str = Query(default="", max_length=100),
    current_user: dict = Depends(get_current_admin_user),
) -> dict[str, Any]:
    rows = await repo.list_apps(_main_id(current_user), category_id=categoryId or None)
    items = [svc.serialize_app(r) for r in rows]
    if statusFilter in ("active", "disabled"):
        items = [i for i in items if i["status"] == statusFilter]
    if keyword.strip():
        kw = keyword.strip().lower()
        items = [i for i in items if kw in i["name"].lower() or kw in i["description"].lower() or kw in i["url"].lower()]
    return {"items": items, "total": len(items)}


@router.post("/apps", status_code=status.HTTP_201_CREATED)
async def create_app(payload: AppPayload, current_user: dict = Depends(get_current_admin_user)) -> dict[str, Any]:
    main_id = _main_id(current_user)
    category = await repo.find_category(main_id, payload.categoryId)
    if category is None:
        raise HTTPException(status_code=400, detail="所属分类不存在")
    doc = {
        "category_id": payload.categoryId,
        "name": payload.name.strip(),
        "description": payload.description.strip(),
        "icon": payload.icon.strip() or "apps",
        "icon_url": payload.iconUrl.strip(),
        "icon_color": payload.iconColor.strip(),
        "url": _validate_url(payload.url),
        "open_mode": payload.openMode,
        "display_order": payload.displayOrder,
        "status": payload.status,
        "visibility": svc.normalize_visibility(payload.visibility),
        "tags": [t.strip() for t in payload.tags if t.strip()][:10],
    }
    row = await repo.create_app(main_id, doc)
    await svc.write_audit(_actor(current_user), main_id, "create", str(row["_id"]), {"kind": "app", "name": doc["name"]})
    return svc.serialize_app(row)


@router.put("/apps/{app_id}")
async def update_app(app_id: str, payload: AppPayload, current_user: dict = Depends(get_current_admin_user)) -> dict[str, Any]:
    main_id = _main_id(current_user)
    category = await repo.find_category(main_id, payload.categoryId)
    if category is None:
        raise HTTPException(status_code=400, detail="所属分类不存在")
    doc = {
        "category_id": payload.categoryId,
        "name": payload.name.strip(),
        "description": payload.description.strip(),
        "icon": payload.icon.strip() or "apps",
        "icon_url": payload.iconUrl.strip(),
        "icon_color": payload.iconColor.strip(),
        "url": _validate_url(payload.url),
        "open_mode": payload.openMode,
        "display_order": payload.displayOrder,
        "status": payload.status,
        "visibility": svc.normalize_visibility(payload.visibility),
        "tags": [t.strip() for t in payload.tags if t.strip()][:10],
    }
    row = await repo.update_app(main_id, app_id, doc)
    if row is None:
        raise HTTPException(status_code=404, detail="应用不存在")
    await svc.write_audit(_actor(current_user), main_id, "update", app_id, {"kind": "app", "name": doc["name"]})
    return svc.serialize_app(row)


@router.delete("/apps/{app_id}")
async def delete_app(app_id: str, current_user: dict = Depends(get_current_admin_user)) -> dict[str, bool]:
    main_id = _main_id(current_user)
    ok = await repo.delete_app(main_id, app_id)
    if not ok:
        raise HTTPException(status_code=404, detail="应用不存在")
    await svc.write_audit(_actor(current_user), main_id, "delete", app_id, {"kind": "app"})
    return {"success": True}


@router.get("/summary")
async def summary(current_user: dict = Depends(get_current_admin_user)) -> dict[str, Any]:
    main_id = _main_id(current_user)
    cats = await repo.list_categories(main_id)
    apps = await repo.list_apps(main_id)
    active_apps = [a for a in apps if a.get("status") == "active"]
    iframe_count = sum(1 for a in apps if a.get("open_mode") == "iframe")
    return {
        "categoryCount": len(cats),
        "activeCategoryCount": sum(1 for c in cats if c.get("status") == "active"),
        "appCount": len(apps),
        "activeAppCount": len(active_apps),
        "iframeCount": iframe_count,
        "windowCount": len(apps) - iframe_count,
        "scopedCount": sum(1 for a in apps if (a.get("visibility") or {}).get("scopeType") == "scoped"),
    }


# --- Runtime catalog for employees (admin JWT or end-user token) ---

@router.get("/visible")
async def visible_catalog(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    ctx = await svc.resolve_user_context_from_token(token)
    if ctx is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录状态无效或已过期")

    main_id = ctx["main_id"]
    if ctx["is_admin"]:
        rows = await repo.list_apps(main_id, status="active")
        cats = await repo.list_categories(main_id, include_disabled=False)
    else:
        dept_ids, role_ids = await svc.build_user_scopes(main_id, ctx["user_id"])
        rows = await repo.resolve_visible_apps(
            main_id, user_id=ctx["user_id"], dept_ids=dept_ids, role_ids=role_ids, is_admin=False,
        )
        cats = await repo.list_categories(main_id, include_disabled=False)
    return await svc.build_visible_catalog(rows, cats)
