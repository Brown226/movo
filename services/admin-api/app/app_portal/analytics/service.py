"""Business aggregation and response assembly for app-portal analytics."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any

from . import repository as repo
from .filters import AnalyticsFilter


def _iso(value: Any) -> str:
    if isinstance(value, str):
        return value
    if not isinstance(value, datetime):
        return ""
    dt = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _change_pct(current: float, previous: float) -> float | None:
    if previous <= 0:
        return None
    return round((current - previous) / previous * 100.0, 1)


def _normalize_stats_row(row: dict[str, Any] | None) -> dict[str, Any]:
    row = row or {}
    opens = int(row.get("opens") or 0)
    users = int(row.get("users") or 0)
    iframe_opens = int(row.get("iframeOpens") or 0)
    iframe_duration = float(row.get("iframeDuration") or 0.0)
    avg_duration = round(iframe_duration / iframe_opens, 1) if iframe_opens else 0.0
    return {
        "opens": opens,
        "users": users,
        "iframeOpens": iframe_opens,
        "avgDurationSeconds": avg_duration,
        "lastUsedAt": _iso(row.get("lastUsedAt")),
        "lastAppName": str(row.get("lastAppName") or ""),
        "lastCategoryId": str(row.get("lastCategoryId") or ""),
        "lastCategoryName": str(row.get("lastCategoryName") or ""),
        "lastOpenMode": str(row.get("lastOpenMode") or "iframe"),
    }


def _stats_map(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(r.get("_id") or ""): _normalize_stats_row(r) for r in rows}


def _cat_name_map(cats: list[dict[str, Any]]) -> dict[str, str]:
    return {str(c["_id"]): str(c.get("name") or "") for c in cats}


def _build_app_rows(
    f: AnalyticsFilter,
    cur_map: dict[str, dict[str, Any]],
    prev_map: dict[str, dict[str, Any]],
    apps: list[dict[str, Any]],
    cats: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    cat_names = _cat_name_map(cats)
    by_app_catalog = {str(a["_id"]): a for a in apps}
    app_ids = list(dict.fromkeys([*by_app_catalog.keys(), *cur_map.keys()]))

    rows: list[dict[str, Any]] = []
    for app_id in app_ids:
        meta = by_app_catalog.get(app_id)
        st = cur_map.get(app_id)
        normalized = st or _normalize_stats_row(None)
        prev_opens = (prev_map.get(app_id) or {}).get("opens", 0)

        if meta:
            name = str(meta.get("name") or "")
            category_id = str(meta.get("category_id") or "")
            category_name = cat_names.get(category_id, "")
            status = str(meta.get("status") or "active")
            configured_mode = str(meta.get("open_mode") or "iframe")
        else:
            name = normalized["lastAppName"] or app_id
            category_id = normalized["lastCategoryId"]
            category_name = normalized["lastCategoryName"]
            status = "deleted"
            configured_mode = normalized["lastOpenMode"]

        if f.category_id and category_id != f.category_id:
            continue
        rows.append({
            "appId": app_id,
            "name": name,
            "categoryId": category_id,
            "categoryName": category_name,
            "status": status,
            "openMode": configured_mode,
            "opens": normalized["opens"],
            "users": normalized["users"],
            "avgOpensPerUser": round(normalized["opens"] / normalized["users"], 2) if normalized["users"] else 0.0,
            "avgDurationSeconds": normalized["avgDurationSeconds"],
            "prevOpens": prev_opens,
            "changePct": _change_pct(normalized["opens"], prev_opens),
            "lastUsedAt": normalized["lastUsedAt"],
        })

    if f.keyword:
        term = f.keyword.lower()
        rows = [
            r for r in rows
            if term in r["name"].lower() or term in r["categoryName"].lower()
        ]
    total_opens = sum(r["opens"] for r in rows)
    for r in rows:
        r["sharePct"] = round(r["opens"] / total_opens * 100.0, 1) if total_opens else 0.0
    return rows


def _sorted_rows(rows: list[dict[str, Any]], sort_by: str, sort_order: str) -> list[dict[str, Any]]:
    key_map = {
        "opens": "opens",
        "users": "users",
        "avgDuration": "avgDurationSeconds",
        "share": "sharePct",
    }
    key = key_map.get(sort_by, "opens")
    return sorted(rows, key=lambda r: (r[key], r["opens"]), reverse=(sort_order == "desc"))


def _paginate(rows: list[dict[str, Any]], page: int, page_size: int) -> dict[str, Any]:
    total = len(rows)
    start_idx = (page - 1) * page_size
    return {
        "items": rows[start_idx:start_idx + page_size],
        "total": total,
        "page": page,
        "pageSize": page_size,
    }


def _trend_series(rows: list[dict[str, Any]], f: AnalyticsFilter) -> list[dict[str, Any]]:
    by_bucket = {str(r.get("bucket")): r for r in rows}
    start_local = (f.start + f.local_offset).replace(tzinfo=None)
    end_local = (f.end + f.local_offset).replace(tzinfo=None)
    result: list[dict[str, Any]] = []
    if f.hourly_buckets:
        cursor = start_local.replace(minute=0, second=0, microsecond=0)
        step = timedelta(hours=1)
        fmt = "%Y-%m-%d %H"
        label_fmt = "%H:%M" if f.span <= timedelta(hours=12) else "%m-%d %H:00"
        limit = 72
    else:
        cursor = start_local.replace(hour=0, minute=0, second=0, microsecond=0)
        step = timedelta(days=1)
        fmt = "%Y-%m-%d"
        label_fmt = "%m-%d"
        limit = 370

    for _ in range(limit):
        if cursor > end_local:
            break
        key = cursor.strftime(fmt)
        row = by_bucket.get(key) or {}
        result.append({
            "bucket": key,
            "label": cursor.strftime(label_fmt),
            "opens": int(row.get("opens") or 0),
            "users": int(row.get("users") or 0),
        })
        cursor += step
    return result


def _hourly_series(rows: list[dict[str, Any]]) -> list[dict[str, int]]:
    counts = {h: 0 for h in range(24)}
    for r in rows:
        hour = int(r.get("hour") or 0)
        if 0 <= hour <= 23:
            counts[hour] = int(r.get("opens") or 0)
    return [{"hour": h, "opens": counts[h]} for h in range(24)]


def _recent_items(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for r in rows:
        items.append({
            "id": str(r.get("_id") or r.get("session_id") or ""),
            "userName": str(r.get("user_name") or r.get("username") or ""),
            "username": str(r.get("username") or ""),
            "deptName": str(r.get("dept_name") or ""),
            "appId": str(r.get("app_id") or ""),
            "appName": str(r.get("app_name") or ""),
            "openMode": str(r.get("open_mode") or "iframe"),
            "startedAt": _iso(r.get("started_at")),
            "activeSeconds": round(float(r.get("active_seconds") or 0.0)),
            "closed": bool(r.get("closed_at")),
        })
    return items


def _load_error_items(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "appId": str(r.get("app_id") or ""),
            "appName": str(r.get("app_name") or ""),
            "userName": str(r.get("user_name") or r.get("username") or ""),
            "deptName": str(r.get("dept_name") or ""),
            "occurredAt": _iso(r.get("occurred_at")),
        }
        for r in rows
    ]


async def get_app_table(f: AnalyticsFilter, db: Any | None = None) -> dict[str, Any]:
    db = repo.get_analytics_db(db)
    cur_rows, prev_rows = await _collect_cur_prev_stats(db, f)
    apps, cats = await repo.load_catalog(db, f.main_id)
    rows = _build_app_rows(f, _stats_map(cur_rows), _stats_map(prev_rows), apps, cats)
    sorted_rows = _sorted_rows(rows, f.sort_by, f.sort_order)
    page_data = _paginate(sorted_rows, f.page, f.page_size)
    page_data["filteredTotalOpens"] = sum(r["opens"] for r in rows)
    return page_data


async def _collect_cur_prev_stats(db: Any, f: AnalyticsFilter) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    cur_match = repo.usage_match(f, f.start, f.end)
    prev_match = repo.usage_match(f, f.prev_start, f.prev_end)
    cur_rows = await repo.aggregate_by_app(db, cur_match)
    prev_rows = await repo.aggregate_by_app(db, prev_match)
    return cur_rows, prev_rows


async def get_overview(f: AnalyticsFilter, db: Any | None = None) -> dict[str, Any]:
    db = repo.get_analytics_db(db)
    cur_match = repo.usage_match(f, f.start, f.end)
    prev_match = repo.usage_match(f, f.prev_start, f.prev_end)
    cur_stats_rows = await repo.aggregate_by_app(db, cur_match)
    prev_stats_rows = await repo.aggregate_by_app(db, prev_match)
    cur_map = _stats_map(cur_stats_rows)
    prev_map = _stats_map(prev_stats_rows)
    apps, cats = await repo.load_catalog(db, f.main_id)
    cat_names = _cat_name_map(cats)

    opens = sum(s["opens"] for s in cur_map.values())
    prev_opens = sum(s["opens"] for s in prev_map.values())
    users = await repo.aggregate_distinct_users(db, cur_match)
    prev_users = await repo.aggregate_distinct_users(db, prev_match)
    iframe_opens = sum(s["iframeOpens"] for s in cur_map.values())
    iframe_duration = sum(
        float(r.get("iframeDuration") or 0.0) for r in cur_stats_rows
    )
    avg_duration = round(iframe_duration / iframe_opens, 1) if iframe_opens else 0.0

    health_q = repo.health_match(f)
    load_timeouts = await repo.count_health_events(db, health_q, "load_timeout")
    load_success_rate = (
        round(max(0.0, (iframe_opens - load_timeouts) / iframe_opens) * 100.0, 1) if iframe_opens else 100.0
    )

    trend_rows = await repo.aggregate_trend(db, cur_match, f)
    hourly_rows = await repo.aggregate_hourly(db, cur_match, f)
    dept_rows = await repo.aggregate_departments(db, cur_match, limit=15)
    top_user_rows = await repo.aggregate_top_users(db, cur_match, limit=20)
    recent_rows = await repo.find_recent_usage(db, cur_match, limit=30)

    zero_click = []
    for app in apps:
        if str(app.get("status") or "active") != "active":
            continue
        app_id = str(app["_id"])
        if (cur_map.get(app_id) or {}).get("opens", 0) > 0:
            continue
        category_id = str(app.get("category_id") or "")
        if f.category_id and category_id != f.category_id:
            continue
        zero_click.append({
            "appId": app_id,
            "name": str(app.get("name") or ""),
            "categoryName": cat_names.get(category_id, ""),
            "openMode": str(app.get("open_mode") or "iframe"),
            "url": str(app.get("url") or ""),
        })
        if len(zero_click) >= 50:
            break

    load_err_rows = await repo.find_health_events(db, health_q, "load_timeout", limit=20)
    jump_rows = await repo.aggregate_jump_outs(db, health_q, limit=10)
    jump_out_top = []
    for j in jump_rows:
        app_id = str(j.get("appId") or "")
        iframe_cnt = (cur_map.get(app_id) or {}).get("iframeOpens", 0)
        count = int(j.get("jumpOutCount") or 0)
        rate = round(min(100.0, count / iframe_cnt * 100.0), 1) if iframe_cnt else None
        jump_out_top.append({
            "appId": app_id,
            "appName": str(j.get("appName") or ""),
            "jumpOutCount": count,
            "jumpOutRate": rate,
        })

    departments = [
        {
            **d,
            "deptName": d.get("deptName") or "",
            "opens": int(d.get("opens") or 0),
            "users": int(d.get("users") or 0),
        }
        for d in dept_rows
    ]
    for d in departments:
        if not d["deptName"]:
            d["deptName"] = "未分配部门"

    top_users = [
        {
            "userId": str(u.get("userId") or ""),
            "userName": str(u.get("userName") or u.get("username") or ""),
            "username": str(u.get("username") or ""),
            "deptName": str(u.get("deptName") or ""),
            "opens": int(u.get("opens") or 0),
            "durationSeconds": round(float(u.get("durationSeconds") or 0.0)),
        }
        for u in top_user_rows
    ]

    return {
        "summary": {
            "opens": opens,
            "prevOpens": prev_opens,
            "openChangePct": _change_pct(opens, prev_opens),
            "users": users,
            "prevUsers": prev_users,
            "userChangePct": _change_pct(users, prev_users),
            "avgOpensPerUser": round(opens / users, 2) if users else 0.0,
            "avgDurationSeconds": avg_duration,
            "iframeOpens": iframe_opens,
            "loadTimeoutCount": load_timeouts,
            "loadSuccessRate": load_success_rate,
        },
        "trend": _trend_series(trend_rows, f),
        "hourly": _hourly_series(hourly_rows),
        "departments": departments,
        "topUsers": top_users,
        "recent": _recent_items(recent_rows),
        "health": {
            "zeroClickApps": zero_click,
            "loadErrors": _load_error_items(load_err_rows),
            "jumpOutTop": jump_out_top,
        },
        "meta": {
            "start": _iso(f.start),
            "end": _iso(f.end),
            "prevStart": _iso(f.prev_start),
            "prevEnd": _iso(f.prev_end),
        },
    }


async def get_app_detail(f: AnalyticsFilter, app_id: str, db: Any | None = None) -> dict[str, Any]:
    db = repo.get_analytics_db(db)
    app_match = repo.usage_match(f, f.start, f.end, app_id=app_id)
    prev_match = repo.usage_match(f, f.prev_start, f.prev_end, app_id=app_id)
    cur_rows = await repo.aggregate_by_app(db, app_match)
    prev_rows = await repo.aggregate_by_app(db, prev_match)
    apps, cats = await repo.load_catalog(db, f.main_id)
    cur_map = _stats_map(cur_rows)
    prev_map = _stats_map(prev_rows)

    summary_rows = _build_app_rows(f, cur_map, prev_map, apps, cats)
    target_rows = [r for r in summary_rows if r["appId"] == app_id]
    if not target_rows:
        f_clean = replace(f, keyword="", category_id="")
        target_rows = [
            r for r in _build_app_rows(f_clean, cur_map, prev_map, apps, cats)
            if r["appId"] == app_id
        ]
    summary_row = target_rows[0] if target_rows else {
        "appId": app_id, "name": app_id, "categoryId": "", "categoryName": "",
        "status": "deleted", "openMode": "iframe", "opens": 0, "users": 0,
        "avgOpensPerUser": 0.0, "avgDurationSeconds": 0.0, "prevOpens": 0,
        "changePct": None, "lastUsedAt": "", "sharePct": 0.0,
    }

    trend_rows = await repo.aggregate_trend(db, app_match, f)
    dept_rows = await repo.aggregate_departments(db, app_match, limit=10)
    top_user_rows = await repo.aggregate_top_users(db, app_match, limit=10)
    recent_rows = await repo.find_recent_usage(db, app_match, limit=20)

    return {
        "app": summary_row,
        "trend": _trend_series(trend_rows, f),
        "departments": [
            {"deptName": str(d.get("deptName") or "") or "未分配部门", "opens": int(d.get("opens") or 0), "users": int(d.get("users") or 0)}
            for d in dept_rows
        ],
        "topUsers": [
            {
                "userName": str(u.get("userName") or u.get("username") or ""),
                "deptName": str(u.get("deptName") or ""),
                "opens": int(u.get("opens") or 0),
                "durationSeconds": round(float(u.get("durationSeconds") or 0.0)),
            }
            for u in top_user_rows
        ],
        "recent": _recent_items(recent_rows),
    }


async def get_export_rows(f: AnalyticsFilter, db: Any | None = None) -> list[dict[str, Any]]:
    db = repo.get_analytics_db(db)
    cur_rows, prev_rows = await _collect_cur_prev_stats(db, f)
    apps, cats = await repo.load_catalog(db, f.main_id)
    rows = _build_app_rows(f, _stats_map(cur_rows), _stats_map(prev_rows), apps, cats)
    sorted_rows = _sorted_rows(rows, f.sort_by, f.sort_order)
    return sorted_rows[:10000]
