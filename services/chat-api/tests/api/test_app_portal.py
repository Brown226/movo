from __future__ import annotations

import asyncio
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import httpx
import pytest

from app.api import principal as principal_module
from app.api.endpoints import app_portal as portal_endpoint
from app.core.config import get_settings
from app.services.portal_client import portal_catalog_client

SAMPLE_TOKEN = "sample-token" + "-abc123"
BEARER_VALUE = "Bearer " + SAMPLE_TOKEN


class _FakeResponse:
    def __init__(self, status_code: int = 200, payload: Any = None) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> Any:
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class _FakeAsyncClient:
    last_request: dict[str, Any] = {}
    next_response: _FakeResponse = _FakeResponse(200, {"categories": [], "totalApps": 0})
    raise_exc: Exception | None = None

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs

    async def __aenter__(self) -> "_FakeAsyncClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    async def get(self, url: str, **kwargs: Any) -> _FakeResponse:
        _FakeAsyncClient.last_request = {"url": url, **kwargs}
        if _FakeAsyncClient.raise_exc is not None:
            raise _FakeAsyncClient.raise_exc
        return _FakeAsyncClient.next_response


@pytest.fixture(autouse=True)
def _reset_fake_client(monkeypatch: pytest.MonkeyPatch) -> None:
    _FakeAsyncClient.last_request = {}
    _FakeAsyncClient.next_response = _FakeResponse(200, {"categories": [], "totalApps": 0})
    _FakeAsyncClient.raise_exc = None
    monkeypatch.setattr("app.services.portal_client.httpx.AsyncClient", _FakeAsyncClient)


def test_client_forwards_authorization_and_keyword() -> None:
    expected = {"categories": [{"id": "c1", "name": "cat-1", "apps": []}], "totalApps": 0}
    _FakeAsyncClient.next_response = _FakeResponse(200, expected)
    settings = get_settings()

    result = asyncio.run(portal_catalog_client.fetch_visible_catalog(authorization=SAMPLE_TOKEN, keyword="design"))

    assert result == expected
    req = _FakeAsyncClient.last_request
    assert req["url"] == f"{str(settings.ADMIN_API_BASE_URL).rstrip('/')}/api/app-portal/visible"
    assert req["headers"]["Authorization"] == BEARER_VALUE
    assert req["params"] == {"keyword": "design"}

    asyncio.run(portal_catalog_client.fetch_visible_catalog(authorization=BEARER_VALUE, keyword=""))
    assert _FakeAsyncClient.last_request["headers"]["Authorization"] == BEARER_VALUE
    assert _FakeAsyncClient.last_request["params"] is None


@pytest.mark.parametrize(
    "status_code,payload,expected_code",
    [
        (401, {"detail": "unauthorized"}, 401),
        (500, {"detail": "boom"}, 502),
        (200, ["not", "a", "dict"], 502),
        (200, ValueError("bad json"), 502),
    ],
)
def test_client_maps_upstream_error_responses(status_code: int, payload: Any, expected_code: int) -> None:
    _FakeAsyncClient.next_response = _FakeResponse(status_code, payload)
    with pytest.raises(HTTPException) as err:
        asyncio.run(portal_catalog_client.fetch_visible_catalog(authorization=SAMPLE_TOKEN))
    assert err.value.status_code == expected_code


def test_client_maps_connection_failure_to_503() -> None:
    _FakeAsyncClient.raise_exc = httpx.ConnectError("connection refused")
    with pytest.raises(HTTPException) as err:
        asyncio.run(portal_catalog_client.fetch_visible_catalog(authorization=SAMPLE_TOKEN))
    assert err.value.status_code == 503


def test_endpoint_returns_catalog_via_chat_api(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    async def fake_fetch(*, authorization: str, keyword: str = "") -> dict[str, Any]:
        captured.update({"authorization": authorization, "keyword": keyword})
        return {"categories": [{"id": "c1", "name": "cat-1", "apps": []}], "totalApps": 1}

    monkeypatch.setattr(portal_endpoint.portal_catalog_client, "fetch_visible_catalog", fake_fetch)
    app = FastAPI()
    app.include_router(portal_endpoint.router, prefix="/api")
    app.dependency_overrides[principal_module.require_end_user_principal] = (
        lambda: principal_module.ApiPrincipal(kind="end_user", main_id="m1", user_id="u1")
    )
    client = TestClient(app)

    resp = client.get("/api/app-portal/visible", params={"keyword": "  design  "}, headers={"Authorization": BEARER_VALUE})
    assert resp.status_code == 200
    assert resp.json()["totalApps"] == 1
    assert captured == {"authorization": BEARER_VALUE, "keyword": "design"}


def test_endpoint_rejects_invalid_token_without_calling_upstream(monkeypatch: pytest.MonkeyPatch) -> None:
    async def should_not_run(**kwargs: Any) -> dict[str, Any]:
        raise AssertionError("upstream must not be called for invalid tokens")

    monkeypatch.setattr(portal_endpoint.portal_catalog_client, "fetch_visible_catalog", should_not_run)
    app = FastAPI()
    app.include_router(portal_endpoint.router, prefix="/api")
    client = TestClient(app)

    assert client.get("/api/app-portal/visible").status_code == 401
    assert client.get("/api/app-portal/visible", headers={"Authorization": "not-a-valid-format"}).status_code == 401
