from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
from typing import Any

from fastapi import HTTPException
import pytest

from app.api.routes import app_portal as routes
from app.app_portal import repository as repo
from app.app_portal import service as svc
from app.position_roles.constants import POSITION_ROLE_COLLECTION, USER_ROLE_COLLECTION
from app.system_audit.constants import MODULE_LABELS


def _matches(doc: dict[str, Any], query: dict[str, Any] | None) -> bool:
    for key, expected in (query or {}).items():
        actual = doc.get(key)
        if isinstance(expected, dict) and "$in" in expected:
            if actual not in expected["$in"]:
                return False
        elif actual != expected:
            return False
    return True


class _FakeCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = [dict(d) for d in docs]

    def sort(self, keys: Any, direction: int | None = None) -> "_FakeCursor":
        spec = keys if isinstance(keys, list) else [(keys, direction or 1)]
        for field, order in reversed(spec):
            self._docs.sort(key=lambda d, f=field: (d.get(f) is None, d.get(f)), reverse=order < 0)
        return self

    async def to_list(self, length: int | None = None) -> list[dict[str, Any]]:
        rows = [dict(d) for d in self._docs]
        return rows[:length] if length is not None else rows


class _FakeCollection:
    def __init__(self, docs: list[dict[str, Any]] | None = None) -> None:
        self.docs = [dict(d) for d in (docs or [])]

    async def find_one(self, query: dict[str, Any] | None = None, projection: Any = None) -> dict[str, Any] | None:
        for doc in self.docs:
            if _matches(doc, query):
                return dict(doc)
        return None

    def find(self, query: dict[str, Any] | None = None, projection: Any = None) -> _FakeCursor:
        return _FakeCursor([d for d in self.docs if _matches(d, query)])


class _FakeDb:
    def __init__(self, data: dict[str, list[dict[str, Any]]] | None = None) -> None:
        self._collections = {name: _FakeCollection(docs) for name, docs in (data or {}).items()}

    def __getitem__(self, name: str) -> _FakeCollection:
        return self._collections.setdefault(name, _FakeCollection())

    def __getattr__(self, name: str) -> _FakeCollection:
        if name.startswith("_"):
            raise AttributeError(name)
        return self[name]


def _install_db(monkeypatch: pytest.MonkeyPatch, data: dict[str, list[dict[str, Any]]]) -> _FakeDb:
    db = _FakeDb(data)
    monkeypatch.setattr(repo, "get_db", lambda: db)
    monkeypatch.setattr(svc, "get_db", lambda: db)
    return db


def _employee_token(secret: str, token_id: str) -> str:
    digest = hmac.new(secret.encode("utf-8"), token_id.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"u.{token_id}.{digest}"


def test_scoped_visibility_with_empty_targets_is_rejected() -> None:
    with pytest.raises(HTTPException) as err:
        svc.normalize_visibility({"scopeType": "scoped", "departmentIds": [], "roleIds": []})
    assert err.value.status_code == 400


def test_scoped_visibility_keeps_selected_targets() -> None:
    result = svc.normalize_visibility({"scopeType": "scoped", "departmentIds": ["d1", " "], "roleIds": ["r1"]})
    assert result == {"scopeType": "scoped", "departmentIds": ["d1"], "roleIds": ["r1"]}
    assert svc.normalize_visibility({"scopeType": "all"})["scopeType"] == "all"


def test_create_category_route_rejects_empty_scoped(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_db(monkeypatch, {})

    async def fake_next_code(main_id: str) -> str:
        return "cat_1_test"

    monkeypatch.setattr(repo, "next_category_code", fake_next_code)
    payload = routes.CategoryPayload(name="研发工具", visibility={"scopeType": "scoped"})
    with pytest.raises(HTTPException) as err:
        asyncio.run(routes.create_category(payload, current_user={"main_id": "m1", "username": "admin"}))
    assert err.value.status_code == 400


def test_employee_token_requires_valid_hmac_signature(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "unit-test-end-user-secret"
    monkeypatch.setenv("END_USER_AUTH_SECRET", secret)
    expires = datetime.now(timezone.utc) + timedelta(hours=1)
    _install_db(
        monkeypatch,
        {
            "end_user_sessions": [
                {"token_id": "tok-1", "user_id": "user-1", "main_id": "m1", "status": "active", "expires_at": expires},
            ],
            "end_users": [{"_id": "user-1", "status": "active"}],
        },
    )

    forged = f"u.tok-1.{'0' * 64}"
    assert asyncio.run(svc.resolve_user_context_from_token(forged)) is None
    assert asyncio.run(svc.resolve_user_context_from_token(_employee_token("other-secret", "tok-1"))) is None

    valid = _employee_token(secret, "tok-1")
    ctx = asyncio.run(svc.resolve_user_context_from_token(valid))
    assert ctx == {"main_id": "m1", "user_id": "user-1", "is_admin": False}


@pytest.mark.parametrize("aware", [False, True])
def test_expired_employee_session_is_rejected(monkeypatch: pytest.MonkeyPatch, aware: bool) -> None:
    secret = "unit-test-secret-expiry"
    monkeypatch.setenv("END_USER_AUTH_SECRET", secret)
    expires = datetime.now(timezone.utc) - timedelta(minutes=5)
    if not aware:
        expires = expires.replace(tzinfo=None)
    _install_db(
        monkeypatch,
        {
            "end_user_sessions": [
                {"token_id": "tok-old", "user_id": "user-1", "main_id": "m1", "status": "active", "expires_at": expires},
            ],
            "end_users": [{"_id": "user-1", "status": "active"}],
        },
    )
    assert asyncio.run(svc.resolve_user_context_from_token(_employee_token(secret, "tok-old"))) is None


@pytest.mark.parametrize("expired", [True, False])
def test_admin_session_checks_expiry(monkeypatch: pytest.MonkeyPatch, expired: bool) -> None:
    import app.core.security as admin_security
    import app.repositories.org_user_repository as user_repo

    expires = datetime.now(timezone.utc) + (timedelta(hours=-1) if expired else timedelta(hours=2))
    _install_db(
        monkeypatch,
        {
            "admin_sessions": [{"session_id": "sess-1", "status": "active", "expires_at": expires}],
        },
    )
    monkeypatch.setattr(
        admin_security, "decode_access_token",
        lambda token: {"sub": {"username": "admin", "main_id": "m1", "session_id": "sess-1"}},
    )

    async def fake_find_account(username: str, main_id: str):
        return {"_id": "admin-user-1", "status": "active"}

    monkeypatch.setattr(user_repo, "find_account_by_username", fake_find_account)
    result = asyncio.run(svc.resolve_user_context_from_token("any-admin-token"))
    if expired:
        assert result is None
    else:
        assert result is not None and result["is_admin"] is True


def test_build_user_scopes_excludes_disabled_roles(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_db(
        monkeypatch,
        {
            "end_user_org_relations": [{"main_id": "m1", "user_id": "u1", "org_id": "dept-a"}],
            "end_users": [{"_id": "u1", "primary_org_id": "dept-a"}],
            USER_ROLE_COLLECTION: [
                {"main_id": "m1", "user_id": "u1", "role_id": "r-active"},
                {"main_id": "m1", "user_id": "u1", "role_id": "r-disabled"},
            ],
            POSITION_ROLE_COLLECTION: [
                {"_id": "r-active", "main_id": "m1", "status": "active"},
                {"_id": "r-disabled", "main_id": "m1", "status": "disabled"},
            ],
        },
    )
    dept_ids, role_ids = asyncio.run(svc.build_user_scopes("m1", "u1"))
    assert "dept-a" in dept_ids
    assert set(role_ids) == {"r-active"}


def test_visible_catalog_respects_category_and_app_scopes_and_descendants(monkeypatch: pytest.MonkeyPatch) -> None:
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    _install_db(
        monkeypatch,
        {
            "portal_app_categories": [
                {"_id": "c-all", "main_id": "m1", "name": "全员", "status": "active", "display_order": 2,
                 "visibility": {"scopeType": "all"}, "created_at": now},
                {"_id": "c-dept", "main_id": "m1", "name": "指定部门", "status": "active", "display_order": 1,
                 "visibility": {"scopeType": "scoped", "departmentIds": ["dept-root"], "roleIds": []}, "created_at": now},
                {"_id": "c-off", "main_id": "m1", "name": "停用分类", "status": "disabled", "display_order": 3,
                 "visibility": {"scopeType": "all"}, "created_at": now},
            ],
            "portal_apps": [
                {"_id": "app-open", "main_id": "m1", "category_id": "c-all", "name": "公共门户", "url": "https://open.local",
                 "open_mode": "iframe", "status": "active", "display_order": 1, "visibility": {"scopeType": "all"}, "created_at": now},
                {"_id": "app-role", "main_id": "m1", "category_id": "c-all", "name": "角色专属", "url": "https://role.local",
                 "open_mode": "window", "status": "active", "display_order": 2,
                 "visibility": {"scopeType": "scoped", "departmentIds": [], "roleIds": ["r-active"]}, "created_at": now},
                {"_id": "app-child-dept", "main_id": "m1", "category_id": "c-dept", "name": "子部门可见", "url": "https://sub.local",
                 "open_mode": "iframe", "status": "active", "display_order": 1, "visibility": {"scopeType": "all"}, "created_at": now},
                {"_id": "app-disabled", "main_id": "m1", "category_id": "c-all", "name": "已停用应用", "url": "https://off.local",
                 "open_mode": "iframe", "status": "disabled", "display_order": 3, "visibility": {"scopeType": "all"}, "created_at": now},
                {"_id": "app-in-off-cat", "main_id": "m1", "category_id": "c-off", "name": "停用分类下应用", "url": "https://off2.local",
                 "open_mode": "iframe", "status": "active", "display_order": 1, "visibility": {"scopeType": "all"}, "created_at": now},
            ],
            "org_units": [
                {"_id": "dept-root", "main_id": "m1", "parent_id": "", "path_ids": []},
                {"_id": "dept-child", "main_id": "m1", "parent_id": "dept-root", "path_ids": ["dept-root"]},
                {"_id": "dept-grandchild", "main_id": "m1", "parent_id": "dept-child", "path_ids": ["dept-root", "dept-child"]},
            ],
        },
    )

    rows = asyncio.run(repo.resolve_visible_apps("m1", user_id="u1", dept_ids=["dept-grandchild"], role_ids=["r-active"]))
    assert {r["_id"] for r in rows} == {"app-open", "app-role", "app-child-dept"}

    rows_no_role = asyncio.run(repo.resolve_visible_apps("m1", user_id="u2", dept_ids=["dept-root"], role_ids=[]))
    assert {r["_id"] for r in rows_no_role} == {"app-open", "app-child-dept"}

    rows_other_dept = asyncio.run(repo.resolve_visible_apps("m1", user_id="u3", dept_ids=["dept-other"], role_ids=[]))
    assert {r["_id"] for r in rows_other_dept} == {"app-open"}


def test_parent_department_does_not_inherit_child_only_scope(monkeypatch: pytest.MonkeyPatch) -> None:
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    _install_db(
        monkeypatch,
        {
            "portal_app_categories": [
                {"_id": "c1", "main_id": "m1", "name": "分类", "status": "active", "display_order": 1,
                 "visibility": {"scopeType": "all"}, "created_at": now},
            ],
            "portal_apps": [
                {"_id": "app-child", "main_id": "m1", "category_id": "c1", "name": "子部门专属", "url": "https://child.local",
                 "open_mode": "iframe", "status": "active", "display_order": 1,
                 "visibility": {"scopeType": "scoped", "departmentIds": ["dept-child"], "roleIds": []}, "created_at": now},
            ],
            "org_units": [
                {"_id": "dept-root", "main_id": "m1", "parent_id": "", "path_ids": []},
                {"_id": "dept-child", "main_id": "m1", "parent_id": "dept-root", "path_ids": ["dept-root"]},
            ],
        },
    )
    rows_parent = asyncio.run(repo.resolve_visible_apps("m1", user_id="u-parent", dept_ids=["dept-root"], role_ids=[]))
    assert rows_parent == []
    rows_child = asyncio.run(repo.resolve_visible_apps("m1", user_id="u-child", dept_ids=["dept-child"], role_ids=[]))
    assert {r["_id"] for r in rows_child} == {"app-child"}


def test_keyword_filter_matches_name_description_and_tags() -> None:
    rows = [
        {"name": "财务报销助手", "description": "费用报销", "tags": ["费用"]},
        {"name": "工艺查询", "description": "核电工艺参数", "tags": ["工艺"]},
        {"name": "综合办公", "description": "流程审批", "tags": ["财务共享"]},
    ]
    assert len(svc.filter_apps_by_keyword(rows, "财务")) == 2
    assert len(svc.filter_apps_by_keyword(rows, "工艺")) == 1
    assert svc.filter_apps_by_keyword(rows, "  ") == rows


def test_build_visible_catalog_orders_categories_and_includes_display_order() -> None:
    cats = [
        {"_id": "c2", "name": "第二", "display_order": 20, "status": "active"},
        {"_id": "c1", "name": "第一", "display_order": 10, "status": "active"},
    ]
    rows = [
        {"_id": "a1", "category_id": "c2", "name": "应用B", "url": "https://b", "display_order": 5},
        {"_id": "a2", "category_id": "c1", "name": "应用A", "url": "https://a", "display_order": 1},
    ]
    catalog = asyncio.run(svc.build_visible_catalog(rows, cats))
    assert [c["name"] for c in catalog["categories"]] == ["第一", "第二"]
    assert catalog["categories"][0]["displayOrder"] == 10
    assert catalog["categories"][0]["apps"][0]["displayOrder"] == 1
    assert catalog["totalApps"] == 2


def test_audit_uses_shared_middleware_channel() -> None:
    assert MODULE_LABELS.get("app-portal") == "应用中心"
    assert not hasattr(svc, "write_audit")
