import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.endpoints import account_recovery, product
from app.core import config as config_module
from app.core import db as db_module
from app.product import extensions


class _Collection:
    def __init__(self, row=None, error=None):
        self.row = row
        self.error = error

    async def find_one(self, query):
        if self.error:
            raise self.error
        return self.row

    def __getitem__(self, name):
        return self


class _Database:
    def __init__(self, collection):
        self.collection = collection

    def __getitem__(self, name):
        return self.collection


def test_configured_registration_mode_reads_invite(monkeypatch):
    monkeypatch.setattr(db_module, "get_db", lambda: _Database(_Collection({"mode": "invite"})))
    assert asyncio.run(extensions.configured_registration_mode()) == "invite"


def test_registration_mode_fail_closed_when_db_unavailable(monkeypatch):
    monkeypatch.setattr(db_module, "get_db", lambda: _Database(_Collection(error=RuntimeError("db down"))))
    with pytest.raises(RuntimeError):
        asyncio.run(extensions.configured_registration_mode())
    capabilities = asyncio.run(product.product_capabilities())
    assert capabilities["registrationMode"] == "invite"
    assert capabilities["features"]["selfRegistration"] is False


def test_self_registration_allowed_in_self_mode(monkeypatch):
    monkeypatch.setattr(db_module, "get_db", lambda: _Database(_Collection({"mode": "self"})))
    assert asyncio.run(account_recovery.is_self_registration_allowed()) is True
    asyncio.run(account_recovery._require_self_registration_enabled())
    capabilities = asyncio.run(product.product_capabilities())
    assert capabilities["features"]["selfRegistration"] is True
    assert capabilities["registrationMode"] == "self"


def test_self_registration_denied_in_invite_mode(monkeypatch):
    monkeypatch.setattr(db_module, "get_db", lambda: _Database(_Collection({"mode": "invite"})))
    assert asyncio.run(account_recovery.is_self_registration_allowed()) is False
    with pytest.raises(HTTPException) as denied:
        asyncio.run(account_recovery._require_self_registration_enabled())
    assert denied.value.status_code == 403
    assert denied.value.detail == "self_registration_disabled"
    capabilities = asyncio.run(product.product_capabilities())
    assert capabilities["features"]["selfRegistration"] is False
    assert capabilities["registrationMode"] == "invite"


def test_explicit_disable_overrides_self_mode(monkeypatch):
    monkeypatch.setattr(db_module, "get_db", lambda: _Database(_Collection({"mode": "self"})))
    monkeypatch.setattr(config_module, "get_settings", lambda: SimpleNamespace(SELF_REGISTRATION_ENABLED=False))
    with pytest.raises(HTTPException) as denied:
        asyncio.run(account_recovery._require_self_registration_enabled())
    assert denied.value.status_code == 403

