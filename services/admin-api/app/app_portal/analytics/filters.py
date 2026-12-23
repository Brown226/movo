"""Validated time range and filter parameters for app-portal analytics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

MAX_RANGE_DAYS = 366


@dataclass(frozen=True)
class AnalyticsFilter:
    main_id: str
    start: datetime
    end: datetime
    prev_start: datetime
    prev_end: datetime
    category_id: str
    open_mode: str
    keyword: str
    sort_by: str
    sort_order: str
    page: int
    page_size: int
    tz_offset_minutes: int

    @property
    def span(self) -> timedelta:
        return self.end - self.start

    @property
    def hourly_buckets(self) -> bool:
        return self.span <= timedelta(hours=48)

    @property
    def local_offset(self) -> timedelta:
        return timedelta(minutes=-self.tz_offset_minutes)


def _parse_iso_utc(value: str) -> datetime:
    raw = str(value or "").strip()
    if not raw:
        raise HTTPException(status_code=400, detail="invalid_analytics_range")
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="invalid_analytics_range") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def mongo_tz_string(tz_offset_minutes: int) -> str:
    local_minutes = -int(tz_offset_minutes)
    sign = "+" if local_minutes >= 0 else "-"
    absolute = abs(local_minutes)
    return f"{sign}{absolute // 60:02d}:{absolute % 60:02d}"


def build_filter(
    *,
    main_id: str,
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
) -> AnalyticsFilter:
    start_dt = _parse_iso_utc(start)
    end_dt = _parse_iso_utc(end)
    span = end_dt - start_dt
    if span <= timedelta(0):
        raise HTTPException(status_code=400, detail="invalid_analytics_range")
    if span > timedelta(days=MAX_RANGE_DAYS + 1):
        raise HTTPException(status_code=400, detail="invalid_analytics_range")
    if open_mode not in {"all", "iframe", "window"}:
        open_mode = "all"
    if sort_by not in {"opens", "users", "avgDuration", "share"}:
        sort_by = "opens"
    sort_order = "asc" if sort_order == "asc" else "desc"
    page = max(1, min(int(page), 100000))
    page_size = max(1, min(int(page_size), 100))
    tz_offset = max(-720, min(int(tz_offset), 840))
    return AnalyticsFilter(
        main_id=str(main_id or "default"),
        start=start_dt,
        end=end_dt,
        prev_start=start_dt - span,
        prev_end=start_dt,
        category_id=str(category_id or "").strip(),
        open_mode=open_mode,
        keyword=str(keyword or "").strip(),
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
        tz_offset_minutes=tz_offset,
    )
