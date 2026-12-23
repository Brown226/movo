"""MongoDB aggregations for app-portal usage and health metrics."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pymongo.errors import OperationFailure

from app.core.db import get_db

from ..repository import APP_COLLECTION, CATEGORY_COLLECTION
from .filters import AnalyticsFilter, mongo_tz_string

USAGE_COLLECTION = "portal_app_usage"
HEALTH_COLLECTION = "portal_app_health_events"


def get_analytics_db(db: Any | None = None) -> Any:
    return db if db is not None else get_db()


async def ensure_indexes(db: Any | None = None) -> None:
    db = get_analytics_db(db)
    try:
        await db[USAGE_COLLECTION].create_index(
            [("main_id", 1), ("session_id", 1)], unique=True, name="portal_usage_main_session_unique"
        )
        await db[USAGE_COLLECTION].create_index(
            [("main_id", 1), ("started_at", -1)], name="portal_usage_main_time"
        )
        await db[USAGE_COLLECTION].create_index(
            [("main_id", 1), ("app_id", 1), ("started_at", -1)], name="portal_usage_main_app_time"
        )
        await db[USAGE_COLLECTION].create_index(
            [("expires_at", 1)], expireAfterSeconds=0, name="portal_usage_ttl"
        )
        await db[HEALTH_COLLECTION].create_index(
            [("main_id", 1), ("occurred_at", -1)], name="portal_health_main_time"
        )
        await db[HEALTH_COLLECTION].create_index(
            [("main_id", 1), ("app_id", 1), ("occurred_at", -1)], name="portal_health_main_app_time"
        )
        await db[HEALTH_COLLECTION].create_index(
            [("expires_at", 1)], expireAfterSeconds=0, name="portal_health_ttl"
        )
    except OperationFailure:
        pass


def usage_match(f: AnalyticsFilter, start: datetime, end: datetime, app_id: str = "") -> dict[str, Any]:
    match: dict[str, Any] = {
        "main_id": f.main_id,
        "started_at": {"$gte": start, "$lt": end},
    }
    if f.category_id:
        match["category_id"] = f.category_id
    if f.open_mode in {"iframe", "window"}:
        match["open_mode"] = f.open_mode
    if app_id:
        match["app_id"] = app_id
    return match


def health_match(f: AnalyticsFilter) -> dict[str, Any]:
    return {"main_id": f.main_id, "occurred_at": {"$gte": f.start, "$lt": f.end}}


async def _aggregate(db: Any, collection: str, pipeline: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return await db[collection].aggregate(pipeline).to_list(length=2000)


async def aggregate_by_app(db: Any, match: dict[str, Any]) -> list[dict[str, Any]]:
    pipeline: list[dict[str, Any]] = [
        {"$match": match},
        {
            "$group": {
                "_id": "$app_id",
                "opens": {"$sum": 1},
                "usersArr": {"$addToSet": "$user_id"},
                "iframeOpens": {"$sum": {"$cond": [{"$eq": ["$open_mode", "iframe"]}, 1, 0]}},
                "iframeDuration": {
                    "$sum": {"$cond": [{"$eq": ["$open_mode", "iframe"]}, "$active_seconds", 0]}
                },
                "lastUsedAt": {"$max": "$started_at"},
                "lastAppName": {"$last": "$app_name"},
                "lastCategoryName": {"$last": "$category_name"},
                "lastCategoryId": {"$last": "$category_id"},
                "lastOpenMode": {"$last": "$open_mode"},
            }
        },
        {
            "$project": {
                "opens": 1,
                "users": {"$size": "$usersArr"},
                "iframeOpens": 1,
                "iframeDuration": 1,
                "lastUsedAt": 1,
                "lastAppName": 1,
                "lastCategoryName": 1,
                "lastCategoryId": 1,
                "lastOpenMode": 1,
            }
        },
    ]
    return await _aggregate(db, USAGE_COLLECTION, pipeline)


async def aggregate_distinct_users(db: Any, match: dict[str, Any]) -> int:
    pipeline: list[dict[str, Any]] = [
        {"$match": match},
        {"$group": {"_id": "$user_id"}},
        {"$count": "count"},
    ]
    rows = await _aggregate(db, USAGE_COLLECTION, pipeline)
    return int(rows[0]["count"]) if rows else 0


async def aggregate_trend(db: Any, match: dict[str, Any], f: AnalyticsFilter) -> list[dict[str, Any]]:
    fmt = "%Y-%m-%d %H" if f.hourly_buckets else "%Y-%m-%d"
    tz_str = mongo_tz_string(f.tz_offset_minutes)
    pipeline: list[dict[str, Any]] = [
        {"$match": match},
        {
            "$group": {
                "_id": {"$dateToString": {"format": fmt, "date": "$started_at", "timezone": tz_str}},
                "opens": {"$sum": 1},
                "usersArr": {"$addToSet": "$user_id"},
            }
        },
        {"$project": {"_id": 0, "bucket": "$_id", "opens": 1, "users": {"$size": "$usersArr"}}},
        {"$sort": {"bucket": 1}},
    ]
    return await _aggregate(db, USAGE_COLLECTION, pipeline)


async def aggregate_hourly(db: Any, match: dict[str, Any], f: AnalyticsFilter) -> list[dict[str, int]]:
    tz_str = mongo_tz_string(f.tz_offset_minutes)
    pipeline: list[dict[str, Any]] = [
        {"$match": match},
        {
            "$group": {
                "_id": {"$hour": {"date": "$started_at", "timezone": tz_str}},
                "opens": {"$sum": 1},
            }
        },
        {"$project": {"_id": 0, "hour": "$_id", "opens": 1}},
    ]
    return await _aggregate(db, USAGE_COLLECTION, pipeline)


async def aggregate_departments(
    db: Any, match: dict[str, Any], limit: int = 15
) -> list[dict[str, Any]]:
    pipeline: list[dict[str, Any]] = [
        {"$match": match},
        {
            "$group": {
                "_id": "$dept_id",
                "deptName": {"$last": "$dept_name"},
                "opens": {"$sum": 1},
                "usersArr": {"$addToSet": "$user_id"},
            }
        },
        {"$project": {"_id": 0, "deptId": "$_id", "deptName": 1, "opens": 1, "users": {"$size": "$usersArr"}}},
        {"$sort": {"opens": -1, "users": -1}},
        {"$limit": limit},
    ]
    return await _aggregate(db, USAGE_COLLECTION, pipeline)


async def aggregate_top_users(
    db: Any, match: dict[str, Any], limit: int = 20
) -> list[dict[str, Any]]:
    pipeline: list[dict[str, Any]] = [
        {"$match": match},
        {
            "$group": {
                "_id": "$user_id",
                "userName": {"$last": "$user_name"},
                "username": {"$last": "$username"},
                "deptName": {"$last": "$dept_name"},
                "opens": {"$sum": 1},
                "durationSeconds": {"$sum": "$active_seconds"},
            }
        },
        {
            "$project": {
                "_id": 0, "userId": "$_id", "userName": 1, "username": 1,
                "deptName": 1, "opens": 1, "durationSeconds": 1,
            }
        },
        {"$sort": {"opens": -1, "durationSeconds": -1}},
        {"$limit": limit},
    ]
    return await _aggregate(db, USAGE_COLLECTION, pipeline)


async def find_recent_usage(
    db: Any, match: dict[str, Any], limit: int = 30
) -> list[dict[str, Any]]:
    cursor = db[USAGE_COLLECTION].find(match).sort("started_at", -1).limit(limit)
    return await cursor.to_list(length=limit)


async def find_health_events(
    db: Any, match: dict[str, Any], event_type: str = "", limit: int = 20
) -> list[dict[str, Any]]:
    query = {**match, "type": event_type} if event_type else dict(match)
    cursor = db[HEALTH_COLLECTION].find(query).sort("occurred_at", -1).limit(limit)
    return await cursor.to_list(length=limit)


async def count_health_events(db: Any, match: dict[str, Any], event_type: str) -> int:
    return await db[HEALTH_COLLECTION].count_documents({**match, "type": event_type})


async def aggregate_jump_outs(db: Any, match: dict[str, Any], limit: int = 10) -> list[dict[str, Any]]:
    pipeline: list[dict[str, Any]] = [
        {"$match": {**match, "type": "jump_out"}},
        {"$group": {"_id": "$app_id", "appName": {"$last": "$app_name"}, "jumpOutCount": {"$sum": 1}}},
        {"$project": {"_id": 0, "appId": "$_id", "appName": 1, "jumpOutCount": 1}},
        {"$sort": {"jumpOutCount": -1}},
        {"$limit": limit},
    ]
    return await _aggregate(db, HEALTH_COLLECTION, pipeline)


async def load_catalog(db: Any, main_id: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    apps = await db[APP_COLLECTION].find({"main_id": main_id}).to_list(length=2000)
    cats = await db[CATEGORY_COLLECTION].find({"main_id": main_id}).to_list(length=1000)
    return apps, cats
