from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import io
import uuid

from fastapi import HTTPException
import openpyxl
import pytest
from motor.motor_asyncio import AsyncIOMotorClient

from app.app_portal.analytics import export as export_mod
from app.app_portal.analytics import service as svc
from app.app_portal.analytics.filters import build_filter


@pytest.fixture
def real_db():
    loop = asyncio.new_event_loop()
    client = AsyncIOMotorClient("mongodb://127.0.0.1:27017", io_loop=loop, serverSelectionTimeoutMS=3000)
    name = f"movo_portal_analytics_test_{uuid.uuid4().hex[:10]}"
    db = client[name]
    try:
        loop.run_until_complete(db.command("ping"))
        yield loop, db
    finally:
        loop.run_until_complete(client.drop_database(name))
        loop.close()
        client.close()


def _seed(loop, db):
    now = datetime.now(timezone.utc) - timedelta(hours=6)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    docs = []

    def usage(sid, app_id, app_name, cat_id, cat_name, mode, uid, uname, dept_id, dept_name, offset_s, dur):
        t = start + timedelta(seconds=offset_s)
        return {
            "_id": sid, "main_id": "m-test", "session_id": sid,
            "app_id": app_id, "app_name": app_name, "category_id": cat_id, "category_name": cat_name,
            "user_id": uid, "username": uname, "user_name": uname, "dept_id": dept_id, "dept_name": dept_name,
            "open_mode": mode, "open_channel": "card", "from_search": False,
            "started_at": t, "last_active_at": t + timedelta(seconds=dur),
            "active_seconds": float(dur), "heartbeat_count": int(dur // 30),
            "closed_at": t + timedelta(seconds=dur), "close_reason": "back",
            "expires_at": t + timedelta(days=180),
        }

    # Current window (last 24h from start): apps a1, a2, deleted app a-del
    docs.append(usage("u1", "a1", "协同助手", "c1", "办公应用", "iframe", "user-1", "张三", "d1", "部门一", 3600, 120))
    docs.append(usage("u2", "a1", "协同助手", "c1", "办公应用", "iframe", "user-2", "李四", "d2", "部门二", 7200, 60))
    docs.append(usage("u3", "a1", "协同助手", "c1", "办公应用", "iframe", "user-1", "张三", "d1", "部门一", 10800, 180))
    docs.append(usage("u4", "a2", "外部搜索", "c1", "办公应用", "window", "user-1", "张三", "d1", "部门一", 14400, 0))
    docs.append(usage("u5", "a2", "外部搜索", "c1", "办公应用", "window", "user-3", "王五", "d2", "部门二", 18000, 0))
    docs.append(usage("u6", "a-del", "已下线应用=1+1", "c1", "办公应用", "iframe", "user-2", "李四", "d2", "部门二", 21600, 90))

    # Previous window (-24h to 0 relative to start): 3 opens of a1 (so app a1 grew from 3 -> 3)
    for i in range(3):
        docs.append(usage(f"prev-{i}", "a1", "协同助手", "c1", "办公应用", "iframe", "user-1", "张三", "d1", "部门一", -3600 * (i + 1), 50))

    loop.run_until_complete(db["portal_app_usage"].insert_many(docs))
    loop.run_until_complete(db["portal_app_categories"].insert_many([
        {"_id": "c1", "main_id": "m-test", "name": "办公应用"},
        {"_id": "c2", "main_id": "m-test", "name": "测试工具"},
    ]))
    loop.run_until_complete(db["portal_apps"].insert_many([
        {"_id": "a1", "main_id": "m-test", "category_id": "c1", "name": "协同助手", "open_mode": "iframe", "url": "/a1", "status": "active"},
        {"_id": "a2", "main_id": "m-test", "category_id": "c1", "name": "外部搜索", "open_mode": "window", "url": "https://b", "status": "active"},
        {"_id": "a3", "main_id": "m-test", "category_id": "c2", "name": "零点击应用", "open_mode": "iframe", "url": "/a3", "status": "active"},
        {"_id": "a4", "main_id": "m-test", "category_id": "c2", "name": "停用应用", "open_mode": "iframe", "url": "/a4", "status": "disabled"},
    ]))
    loop.run_until_complete(db["portal_app_health_events"].insert_many([
        {"main_id": "m-test", "session_id": "u1", "type": "load_timeout", "app_id": "a1", "app_name": "协同助手",
         "user_name": "张三", "occurred_at": start + timedelta(seconds=3700), "expires_at": now + timedelta(days=180)},
        {"main_id": "m-test", "session_id": "u2", "type": "load_timeout", "app_id": "a1", "app_name": "协同助手",
         "user_name": "李四", "occurred_at": start + timedelta(seconds=7300), "expires_at": now + timedelta(days=180)},
        {"main_id": "m-test", "session_id": "u3", "type": "jump_out", "app_id": "a1", "app_name": "协同助手",
         "occurred_at": start + timedelta(seconds=10900), "expires_at": now + timedelta(days=180)},
    ]))
    return start, start + timedelta(days=1)


def _filter(start, end, **kw):
    return build_filter(main_id="m-test", start=start.isoformat(), end=end.isoformat(), tz_offset=-480, **kw)


def test_overview_kpis_uv_iframe_duration_and_health(real_db) -> None:
    loop, db = real_db
    start, end = _seed(loop, db)
    data = loop.run_until_complete(svc.get_overview(_filter(start, end), db=db))

    s = data["summary"]
    assert s["opens"] == 6
    assert s["prevOpens"] == 3
    assert s["openChangePct"] == 100.0
    # user-1, user-2, user-3 -> UV is 3 (user-1 used 3 apps/opens)
    assert s["users"] == 3
    assert s["avgOpensPerUser"] == 2.0
    # iframe durations: 120 + 60 + 180 + 90 = 450 across 4 iframe opens -> avg 112.5
    assert s["iframeOpens"] == 4
    assert s["avgDurationSeconds"] == 112.5
    assert s["loadTimeoutCount"] == 2
    assert s["loadSuccessRate"] == 50.0

    assert sum(p["opens"] for p in data["trend"]) == 6
    assert sum(h["opens"] for h in data["hourly"]) == 6 and len(data["hourly"]) == 24
    assert len(data["topUsers"]) == 3 and data["topUsers"][0]["userName"] == "张三"  # 张三 3 opens
    assert len(data["recent"]) == 6

    health = data["health"]
    assert {a["appId"] for a in health["zeroClickApps"]} == {"a3"}  # only enabled app with 0 opens
    assert len(health["loadErrors"]) == 2
    assert health["jumpOutTop"][0]["jumpOutCount"] == 1


def test_app_table_filters_sort_deleted_rows_and_detail(real_db) -> None:
    loop, db = real_db
    start, end = _seed(loop, db)

    page = loop.run_until_complete(svc.get_app_table(_filter(start, end, sort_by="opens", sort_order="desc", page_size=3), db=db))
    assert page["total"] == 5  # a1, a2, a3, a4 + deleted a-del
    assert [r["appId"] for r in page["items"]] == ["a1", "a2", "a-del"]
    assert page["items"][2]["status"] == "deleted"
    assert page["items"][0]["sharePct"] == 50.0  # 3 / 6 opens
    # a1 iframe durations: 120, 60, 180 -> avg 120.0s, lastUsedAt must be non-empty ISO
    assert page["items"][0]["avgDurationSeconds"] == 120.0
    assert page["items"][0]["lastUsedAt"]
    # detail summary row must also preserve duration and lastUsedAt
    detail_a1 = loop.run_until_complete(svc.get_app_detail(_filter(start, end), "a1", db=db))
    assert detail_a1["app"]["avgDurationSeconds"] == 120.0 and detail_a1["app"]["lastUsedAt"]

    kw = loop.run_until_complete(svc.get_app_table(_filter(start, end, keyword="零点击"), db=db))
    assert kw["total"] == 1 and kw["items"][0]["appId"] == "a3"

    win = loop.run_until_complete(svc.get_app_table(_filter(start, end, open_mode="window"), db=db))
    a2_row = next(r for r in win["items"] if r["appId"] == "a2")
    assert a2_row["opens"] == 2 and win["filteredTotalOpens"] == 2

    detail = loop.run_until_complete(svc.get_app_detail(_filter(start, end), "a1", db=db))
    assert detail["app"]["opens"] == 3 and detail["app"]["users"] == 2
    assert detail["topUsers"][0]["userName"] == "张三" and detail["topUsers"][0]["opens"] == 2
    assert len(detail["recent"]) == 3
    assert sum(p["opens"] for p in detail["trend"]) == 3


def test_export_xlsx_opens_and_treats_formulas_as_text() -> None:
    data = export_mod.workbook_bytes([
        {"name": "=SUM(1+1)", "categoryName": "分类", "status": "active", "openMode": "iframe",
         "opens": 3, "users": 2, "avgOpensPerUser": 1.5, "avgDurationSeconds": 10.0,
         "sharePct": 50.0, "changePct": None, "lastUsedAt": "2026-12-24T00:00:00Z"},
    ], "zh-CN")
    wb = openpyxl.load_workbook(io.BytesIO(data))
    ws = wb.active
    assert ws.max_column == 11 and ws.max_row == 2
    assert ws["A2"].value == "=SUM(1+1)" and ws["A2"].data_type == "s"
    assert ws["C2"].value == "启用"


def test_invalid_time_range_raises_400() -> None:
    now = datetime.now(timezone.utc)
    with pytest.raises(HTTPException) as err:
        build_filter(main_id="m", start=now.isoformat(), end=(now - timedelta(hours=1)).isoformat())
    assert err.value.status_code == 400
