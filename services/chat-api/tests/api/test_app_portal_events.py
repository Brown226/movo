from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any

from bson import ObjectId
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from app.api import principal as principal_module
from app.api.endpoints import app_portal as portal_endpoint
from app.services import portal_usage as usage_mod
from app.services.portal_usage import PortalEventsBatchRequest, PortalUsageService


def _matches(doc: dict[str, Any], query: dict[str, Any] | None) -> bool:
    for key, expected in (query or {}).items():
        actual = doc.get(key)
        if isinstance(expected, dict) and "$in" in expected:
            if actual not in expected["$in"]:
                return False
        elif actual != expected:
            return False
    return True


class _Cursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = [dict(d) for d in docs]

    async def to_list(self, length: int | None = None) -> list[dict[str, Any]]:
        return self._docs[:length] if length is not None else self._docs


class _Collection:
    def __init__(self, docs: list[dict[str, Any]] | None = None) -> None:
        self.docs = [dict(d) for d in (docs or [])]

    async def create_index(self, *args: Any, **kwargs: Any) -> None:
        return None

    def find(self, query: dict[str, Any] | None = None, projection: Any = None) -> _Cursor:
        return _Cursor([d for d in self.docs if _matches(d, query)])

    async def find_one(self, query: dict[str, Any] | None = None, projection: Any = None) -> dict[str, Any] | None:
        for d in self.docs:
            if _matches(d, query):
                return dict(d)
        return None

    async def insert_one(self, doc: dict[str, Any]) -> Any:
        self.docs.append(dict(doc))
        return type("InsertResult", (), {"inserted_id": doc.get("_id")})()

    async def update_one(self, query: dict[str, Any], update: dict[str, Any], upsert: bool = False) -> Any:
        for d in self.docs:
            if _matches(d, query):
                for k, v in (update.get("$set") or {}).items():
                    d[k] = v
                for k, v in (update.get("$inc") or {}).items():
                    d[k] = d.get(k, 0) + v
                return type("FakeResult", (), {"upserted_id": None})()
        if upsert:
            new_doc = {**(query or {}), **(update.get("$setOnInsert") or {})}
            new_doc.setdefault("_id", f"fake-{len(self.docs) + 1}")
            self.docs.append(new_doc)
            return type("FakeResult", (), {"upserted_id": "new-id"})()
        return type("FakeResult", (), {"upserted_id": None})()


class _Db:
    def __init__(self) -> None:
        self._cols: dict[str, _Collection] = {}

    def __getitem__(self, name: str) -> _Collection:
        return self._cols.setdefault(name, _Collection())

    def seed(self, name: str, docs: list[dict[str, Any]]) -> None:
        self._cols[name] = _Collection(docs)


def _fixture_db() -> _Db:
    db = _Db()
    uid = ObjectId()
    db.seed("end_users", [{
        "_id": uid, "main_id": "m1", "login_name": "tiankd", "name": "员工A",
        "primary_org_id": "dept-1", "status": "active",
    }])
    db.seed("org_units", [{"_id": "dept-1", "main_id": "m1", "name": "企业总部"}])
    db.seed("portal_app_categories", [
        {"_id": "cat-1", "main_id": "m1", "name": "办公应用"},
        {"_id": "cat-2", "main_id": "m1", "name": "测试工具"},
    ])
    db.seed("portal_apps", [
        {"_id": "app-iframe", "main_id": "m1", "category_id": "cat-1", "name": "协同助手", "open_mode": "iframe"},
        {"_id": "app-window", "main_id": "m1", "category_id": "cat-2", "name": "外部搜索", "open_mode": "window"},
    ])
    return db, uid


def _principal(uid: ObjectId) -> principal_module.ApiPrincipal:
    return principal_module.ApiPrincipal(kind="end_user", main_id="m1", user_id=str(uid))


def test_iframe_open_heartbeat_close_duration_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    db, uid = _fixture_db()
    clock = [datetime(2026, 12, 24, 1, 0, tzinfo=timezone.utc)]
    monkeypatch.setattr(usage_mod, "_utcnow", lambda: clock[0])
    service = PortalUsageService()
    principal = _principal(uid)

    open_event = PortalEventsBatchRequest.model_validate({"events": [
        {"type": "open", "sessionId": "s-1", "appId": "app-iframe", "openMode": "iframe", "fromSearch": True},
    ]}).events
    # Duplicate open with same sessionId is ignored.
    assert asyncio.run(service.record_events(principal=principal, events=open_event + open_event, db=db)) == {"accepted": 1}
    assert len(db["portal_app_usage"].docs) == 1
    doc = db["portal_app_usage"].docs[0]
    assert doc["app_name"] == "协同助手" and doc["category_name"] == "办公应用"
    assert doc["user_name"] == "员工A" and doc["dept_name"] == "企业总部"
    assert doc["from_search"] is True

    # 30s later heartbeat -> +30s
    clock[0] += timedelta(seconds=30)
    asyncio.run(service.record_events(principal=principal, events=PortalEventsBatchRequest.model_validate({
        "events": [{"type": "heartbeat", "sessionId": "s-1", "appId": "app-iframe"}]
    }).events, db=db))
    assert db["portal_app_usage"].docs[0]["active_seconds"] == 30

    # 300s idle gap (> 60s cap) -> adds 0
    clock[0] += timedelta(seconds=300)
    asyncio.run(service.record_events(principal=principal, events=PortalEventsBatchRequest.model_validate({
        "events": [{"type": "heartbeat", "sessionId": "s-1", "appId": "app-iframe"}]
    }).events, db=db))
    assert db["portal_app_usage"].docs[0]["active_seconds"] == 30

    # 10s after that close -> +10s total 40s
    clock[0] += timedelta(seconds=10)
    asyncio.run(service.record_events(principal=principal, events=PortalEventsBatchRequest.model_validate({
        "events": [{"type": "close", "sessionId": "s-1", "appId": "app-iframe", "reason": "back"}]
    }).events, db=db))
    assert db["portal_app_usage"].docs[0]["active_seconds"] == 40
    assert db["portal_app_usage"].docs[0]["closed_at"] is not None

    # Close again is a no-op for active seconds
    clock[0] += timedelta(seconds=5)
    asyncio.run(service.record_events(principal=principal, events=PortalEventsBatchRequest.model_validate({
        "events": [{"type": "close", "sessionId": "s-1", "appId": "app-iframe", "reason": "back"}]
    }).events, db=db))
    assert db["portal_app_usage"].docs[0]["active_seconds"] == 40


def test_unknown_app_is_ignored_and_window_open_has_no_iframe_duration() -> None:
    db, uid = _fixture_db()
    service = PortalUsageService()
    principal = _principal(uid)

    events = PortalEventsBatchRequest.model_validate({"events": [
        {"type": "open", "sessionId": "s-bad", "appId": "not-an-app"},
        {"type": "open", "sessionId": "s-win", "appId": "app-window", "openMode": "window", "openChannel": "card_new_window"},
    ]}).events
    assert asyncio.run(service.record_events(principal=principal, events=events, db=db)) == {"accepted": 1}
    assert len(db["portal_app_usage"].docs) == 1
    assert db["portal_app_usage"].docs[0]["open_mode"] == "window"

    hb = PortalEventsBatchRequest.model_validate({"events": [
        {"type": "heartbeat", "sessionId": "s-win", "appId": "app-window"},
    ]}).events
    asyncio.run(service.record_events(principal=principal, events=hb, db=db))
    assert db["portal_app_usage"].docs[0]["active_seconds"] == 0


def test_health_events_and_route_batch_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    db, uid = _fixture_db()
    app = FastAPI()
    app.include_router(portal_endpoint.router, prefix="/api")
    app.dependency_overrides[principal_module.require_end_user_principal] = lambda: _principal(uid)

    monkeypatch.setattr(usage_mod, "get_db", lambda: db)
    with TestClient(app) as client:
        ok = client.post("/api/app-portal/events", json={"events": [
            {"type": "open", "sessionId": "s-h", "appId": "app-iframe"},
            {"type": "load_timeout", "sessionId": "s-h", "appId": "app-iframe"},
            {"type": "jump_out", "sessionId": "s-h", "appId": "app-iframe"},
        ]})
        assert ok.status_code == 200 and ok.json()["accepted"] == 3
        assert len(db["portal_app_health_events"].docs) == 2

        too_many = client.post("/api/app-portal/events", json={
            "events": [{"type": "open", "sessionId": f"s{i}", "appId": "app-iframe"} for i in range(55)]
        })
        assert too_many.status_code == 422
        bad_type = client.post("/api/app-portal/events", json={
            "events": [{"type": "hack", "sessionId": "x", "appId": "app-iframe"}]
        })
        assert bad_type.status_code == 422

    plain_app = FastAPI()
    plain_app.include_router(portal_endpoint.router, prefix="/api")
    with TestClient(plain_app) as plain_client:
        assert plain_client.post("/api/app-portal/events", json={
            "events": [{"type": "open", "sessionId": "x", "appId": "app-iframe"}]
        }).status_code == 401
