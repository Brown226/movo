import asyncio

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.api.deps import get_current_admin_user
from app.api.routes import directory, system
from app.core import db as db_module
from app.core import registration_mode


class _Collection:
    def __init__(self):
        self.rows = {}

    async def find_one(self, query):
        return self.rows.get(query.get("_id"))

    async def update_one(self, query, values, upsert=False):
        key = query["_id"]
        if key in self.rows:
            self.rows[key].update(values["$set"])
        elif upsert:
            self.rows[key] = {"_id": key, **values["$set"], **values.get("$setOnInsert", {})}

    def __getitem__(self, name):
        return self


class _Database:
    def __init__(self):
        self.system_settings = _Collection()

    def __getitem__(self, name):
        return getattr(self, name)


def test_registration_mode_defaults_to_self_and_toggles():
    db = _Database()
    assert asyncio.run(registration_mode.read_registration_mode(db)) == "self"
    with pytest.raises(HTTPException) as denied:
        asyncio.run(registration_mode.require_invite_registration_enabled(db))
    assert denied.value.status_code == 403
    assert asyncio.run(registration_mode.update_registration_mode(db, "invite")) == "invite"
    asyncio.run(registration_mode.require_invite_registration_enabled(db))
    assert asyncio.run(registration_mode.read_registration_mode(db)) == "invite"
    assert asyncio.run(registration_mode.update_registration_mode(db, "self")) == "self"
    assert asyncio.run(registration_mode.read_registration_mode(db)) == "self"
    with pytest.raises(HTTPException) as denied:
        asyncio.run(registration_mode.require_invite_registration_enabled(db))
    assert denied.value.status_code == 403


def test_invalid_registration_mode_rejected():
    with pytest.raises(HTTPException) as denied:
        asyncio.run(registration_mode.update_registration_mode(_Database(), "unknown"))
    assert denied.value.status_code == 400


def _registration_client(db, monkeypatch):
    monkeypatch.setattr(db_module, "_db", db)
    app = FastAPI()
    app.dependency_overrides[get_current_admin_user] = lambda: {
        "username": "admin",
        "main_id": "10001",
        "org_name": "test",
    }
    app.include_router(system.router, prefix="/api")
    app.include_router(directory.router, prefix="/api/directory")
    return TestClient(app)


def test_registration_mode_routes_and_invite_creation_guard(monkeypatch):
    db = _Database()
    client = _registration_client(db, monkeypatch)

    assert client.get("/api/registration-mode").json() == {"mode": "self"}
    assert client.get("/api/public/registration-mode").json() == {"mode": "self"}
    assert client.put("/api/registration-mode", json={"mode": "bad"}).status_code == 400

    blocked = client.post("/api/directory/invites", json={})
    assert blocked.status_code == 403
    assert blocked.json()["detail"] == "invite_registration_disabled"

    assert client.put("/api/registration-mode", json={"mode": "invite"}).status_code == 200
    assert client.get("/api/registration-mode").json() == {"mode": "invite"}
    assert client.get("/api/public/registration-mode").json() == {"mode": "invite"}

