import asyncio
from datetime import datetime, timedelta
from functools import wraps
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from bson import ObjectId
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.core.end_user_auth import hash_password, verify_password
from app.governance.position_policy import build_effective_policy
from app.services.security_questions import (
    build_security_question_docs,
    validate_security_pairs,
    verify_security_answers,
)
from app.services.account_recovery import (
    fetch_recovery_questions,
    reset_password_with_security_answers,
    update_security_questions_for_user,
)
from app.services.self_registration import list_public_departments, register_end_user
from app.api.endpoints import account_recovery as endpoint


def async_test(function):
    @wraps(function)
    def run():
        return asyncio.run(function())
    return run


def patch_registration_mode(monkeypatch, mode="self"):
    class _Settings:
        async def find_one(self, query):
            return {"_id": "registration_mode", "mode": mode}

    monkeypatch.setattr("app.core.db.get_db", lambda: {"system_settings": _Settings()})


PAIRS = [
    {"question": "您的小学名称是？", "answer": "实验第一小学"},
    {"question": "您的出生地是？", "answer": "石家庄"},
]


def make_user():
    pwd_hash, salt = hash_password("old-password-123")
    sq = build_security_question_docs(PAIRS)
    return {
        "_id": ObjectId(),
        "main_id": "tenant-1",
        "login_name": "alice",
        "name": "Alice",
        "org_name": "Test Org",
        "status": "active",
        "source": "local",
        "password_hash": pwd_hash,
        "password_salt": salt,
        "security_questions": sq,
    }


def make_recovery_db(user):
    db = {}
    for name in ["end_users", "admin_accounts", "end_user_sessions", "admin_sessions"]:
        m = SimpleNamespace(
            find_one=AsyncMock(return_value=user),
            find_one_and_update=AsyncMock(return_value={"password_reset_failures": 1}),
            update_one=AsyncMock(return_value=SimpleNamespace(matched_count=1)),
            update_many=AsyncMock(return_value=SimpleNamespace(modified_count=1)),
        )
        db[name] = m
    return db


@async_test
async def test_security_answers_hashed_and_normalized():
    docs = build_security_question_docs(PAIRS)
    raw = str(docs)
    assert "实验第一小学" not in raw
    assert "石家庄" not in raw
    user = {"security_questions": docs}
    assert await verify_security_answers(user, ["  实验第一小学 ", "石家庄"]) is True
    # 规则更新：2 个密保只需答对任意 1 个，另一题可留空。
    assert await verify_security_answers(user, ["错答案", "石家庄"]) is True
    assert await verify_security_answers(user, ["实验第一小学", "错答案"]) is True
    assert await verify_security_answers(user, ["", "石家庄"]) is True
    assert await verify_security_answers(user, ["  实验第一小学 ", "   "]) is True
    assert await verify_security_answers(user, ["石家庄"]) is False  # 按位置对齐第 1 题，张冠李戴不算对
    assert await verify_security_answers(user, ["实验第一小学"]) is True
    assert await verify_security_answers(user, ["错答案", "错答案二"]) is False
    assert await verify_security_answers(user, ["", ""]) is False
    assert await verify_security_answers(user, []) is False
    case_docs = build_security_question_docs([
        {"question": "First pet?", "answer": "Bingo"},
        {"question": "Birth city?", "answer": "Shijiazhuang"},
    ])
    assert await verify_security_answers({"security_questions": case_docs}, ["bingo", "SHIJIAZHUANG"]) is True


def test_validate_security_pairs_rejects_invalid():
    with pytest.raises(ValueError):
        validate_security_pairs([PAIRS[0]])
    with pytest.raises(ValueError):
        validate_security_pairs([PAIRS[0], PAIRS[0]])
    with pytest.raises(ValueError):
        validate_security_pairs([PAIRS[0], {"question": "Q3?", "answer": "x"}])


@async_test
async def test_fetch_questions_never_leaks_hashes_and_handles_missing_states():
    user = make_user()
    db = make_recovery_db(user)
    cursor = SimpleNamespace(to_list=AsyncMock(return_value=[user]))
    db["end_users"].find = Mock(return_value=cursor)
    data = await fetch_recovery_questions(db, "alice")
    assert data["questions"] == ["您的小学名称是？", "您的出生地是？"]
    assert "answer_hash" not in str(data) and "answer_salt" not in str(data)

    empty = {**user, "security_questions": []}
    db["end_users"].find = Mock(return_value=SimpleNamespace(to_list=AsyncMock(return_value=[empty])))
    decoy_existing = await fetch_recovery_questions(db, "alice")
    assert set(decoy_existing.keys()) == set(data.keys())
    assert len(decoy_existing["questions"]) == 2
    assert decoy_existing["name"] == "" and decoy_existing["orgName"] == ""

    db["end_users"].find = Mock(return_value=SimpleNamespace(to_list=AsyncMock(return_value=[])))
    decoy_missing = await fetch_recovery_questions(db, "nobody")
    assert set(decoy_missing.keys()) == set(data.keys())
    assert len(decoy_missing["questions"]) == 2
    assert decoy_missing["name"] == "" and decoy_missing["orgName"] == ""
    # Deterministic decoys for the same username, different from real questions.
    again = await fetch_recovery_questions(db, "nobody")
    assert again == decoy_missing


@async_test
async def test_wrong_answers_never_rotate_password_and_lock_after_five():
    user = make_user()
    db = make_recovery_db(user)
    db["end_users"].find = Mock(return_value=SimpleNamespace(to_list=AsyncMock(return_value=[user])))
    for i in range(4):
        with pytest.raises(HTTPException) as err:
            await reset_password_with_security_answers(db, user, ["错一", "错二"], "new-password-456")
        assert err.value.status_code == 400
        assert err.value.detail == "invalid_recovery_credentials"
    db["end_users"].find_one_and_update.return_value = {"password_reset_failures": 5}
    with pytest.raises(HTTPException) as err:
        await reset_password_with_security_answers(db, user, ["错一", "错二"], "new-password-456")
    assert err.value.status_code == 429
    db["end_users"].update_many.assert_not_awaited()
    db["end_user_sessions"].update_many.assert_not_awaited()
    lock_call = [c for c in db["end_users"].update_one.call_args_list if "password_reset_locked_until" in c.args[1]["$set"]]
    assert lock_call, "expected lock timestamp update"

    user["password_reset_locked_until"] = datetime.utcnow() + timedelta(minutes=5)
    db["end_users"].update_one.reset_mock()
    with pytest.raises(HTTPException) as err:
        await reset_password_with_security_answers(db, user, ["实验第一小学", "石家庄"], "new-password-456")
    assert err.value.detail == "security_recovery_locked"
    db["end_users"].update_one.assert_not_awaited()


@async_test
async def test_correct_answers_rotate_credentials_and_revoke_sessions():
    user = make_user()
    db = make_recovery_db(user)
    db["end_users"].find = Mock(return_value=SimpleNamespace(to_list=AsyncMock(return_value=[user])))
    await reset_password_with_security_answers(db, user, ["实验第一小学", "石家庄"], "new-password-456")
    query, update = db["end_users"].update_one.call_args_list[0].args
    assert query["_id"] == user["_id"]
    values = update["$set"]
    assert verify_password("new-password-456", values["password_hash"], values["password_salt"])
    assert not verify_password("old-password-123", values["password_hash"], values["password_salt"])
    assert db["end_user_sessions"].update_many.call_args.args[1]["$set"]["status"] == "revoked"
    db["admin_sessions"].update_many.assert_awaited_once()


def fake_self_register_db(existing_user=None):
    state = {"users": [] if existing_user is None else [existing_user], "relations": [], "roles": [], "role_docs": []}

    class Users:
        async def find_one(self, query, *_args):
            for u in state["users"]:
                if query.get("login_name") and u.get("login_name") != query.get("login_name"):
                    continue
                if query.get("email") and u.get("email") != query.get("email"):
                    continue
                return u
            return None

        async def insert_one(self, doc):
            doc["_id"] = ObjectId()
            state["users"].append(doc)
            return SimpleNamespace(inserted_id=doc["_id"])

        async def delete_one(self, query):
            state["users"] = [u for u in state["users"] if u.get("_id") != query["_id"]]

    class SimpleCol:
        def __init__(self, key, rows=None):
            self.key = key
            self.rows = rows if rows is not None else []

        async def insert_one(self, doc):
            self.rows.append(doc)
            return SimpleNamespace(inserted_id=doc.get("_id", ObjectId()))

        async def delete_many(self, query):
            self.rows.clear()

    def match(row, query):
        for k, v in query.items():
            if isinstance(v, dict) and "$in" in v:
                if row.get(k) not in v["$in"]:
                    return False
            elif row.get(k) != v:
                return False
        return True

    class QueryCol(SimpleCol):
        async def find_one(self, query, *_args):
            return next((r for r in self.rows if match(r, query)), None)

    db = {
        "system_bootstrap": SimpleNamespace(find_one=AsyncMock(return_value={"_id": "singleton", "completed": True, "main_id": "tenant-1", "org_name": "MOVO 本地体验"})),
        "end_users": Users(),
        "admin_accounts": QueryCol("admin_accounts", [{"main_id": "tenant-1", "username": "admin", "status": "active"}]),
        "org_units": QueryCol("org_units", [
            {
                "_id": ObjectId("6b2a6f4ee12a3ee847bdfef1"),
                "main_id": "tenant-1",
                "code": "root",
                "name": "企业总部",
                "status": "active",
                "parent_id": None,
                "path_ids": [],
                "path_names": [],
                "created_at": datetime(2026, 1, 1),
            },
            {
                "_id": ObjectId("6b2a6f4ee12a3ee847bdfef2"),
                "main_id": "tenant-1",
                "code": "hb_design_management_digital",
                "name": "数字化管理科",
                "status": "active",
                "parent_id": "6b2a6f4ee12a3ee847bdfef1",
                "path_ids": ["6b2a6f4ee12a3ee847bdfef1"],
                "path_names": ["企业总部"],
                "created_at": datetime(2026, 1, 1, 0, 0, 1),
            },
        ]),
        "position_roles": QueryCol("position_roles", []),
        "end_user_org_relations": SimpleCol("end_user_org_relations", state["relations"]),
        "end_user_position_roles": SimpleCol("end_user_position_roles", state["roles"]),
        "_state": state,
    }
    return db


@async_test
async def test_self_registration_writes_end_users_relations_and_non_admin_role():
    db = fake_self_register_db()
    result = await register_end_user(
        db,
        name="张三",
        login_name="zhangsan",
        password="zhangsan-pass-2026",
        security_questions=PAIRS,
        email="Zhangsan@Example.com",
    )
    assert result["mainId"] == "tenant-1"
    users = db["_state"]["users"]
    assert len(users) == 1
    u = users[0]
    assert u["status"] == "active" and u["source"] == "local"
    assert u["email"] == "zhangsan@example.com"
    assert verify_password("zhangsan-pass-2026", u["password_hash"], u["password_salt"])
    assert "zhangsan-pass-2026" not in str(u)
    assert len(db["_state"]["relations"]) == 1 and db["_state"]["relations"][0]["is_primary"] is True
    assert len(db["_state"]["roles"]) == 1 and db["_state"]["roles"][0]["is_primary"] is True

    role_doc = next(r for r in db["position_roles"].rows if r["system_key"] == "default_member")
    assert role_doc["system_key"] != "full_access_admin"
    policy = build_effective_policy(
        "tenant-1",
        u["_id"],
        [role_doc],
        assigned_role_ids=[role_doc["_id"]],
        migration_completed=True,
    )
    assert policy.allows_capability("content_generation") is True
    assert policy.allows_capability("internal_knowledge") is True


@async_test
async def test_self_registration_uses_selected_department_and_rejects_invalid():
    db = fake_self_register_db()
    chosen = "6b2a6f4ee12a3ee847bdfef2"
    result = await register_end_user(
        db,
        name="李四",
        login_name="lisi",
        password="zhangsan-pass-2026",
        security_questions=PAIRS,
        email="Lisi@Example.com",
        department_id=chosen,
    )
    u = db["_state"]["users"][0]
    assert u["email"] == "lisi@example.com"
    assert u["primary_org_id"] == chosen
    assert result["loginName"] == "lisi"
    assert db["_state"]["relations"][0]["org_id"] == chosen
    assert db["_state"]["relations"][0]["user_id"] == str(u["_id"])

    for idx, bad in enumerate(["not-an-object-id", "6b2a6f4ee12a3ee847bdfe99"]):
        with pytest.raises(HTTPException) as err:
            await register_end_user(
                db,
                name="王五",
                login_name="wangwu",
                password="zhangsan-pass-2026",
                security_questions=PAIRS,
                email=f"wangwu{idx}@example.com",
                department_id=bad,
            )
        assert err.value.status_code == 400
        assert err.value.detail == "department_invalid"


@async_test
async def test_public_departments_return_ordered_tree_for_registration():
    root_id = "6b2a6f4ee12a3ee847bdfef1"
    rows = [
        {"_id": ObjectId(root_id), "main_id": "tenant-1", "code": "root", "name": "企业总部", "status": "active", "parent_id": None, "created_at": datetime(2026, 1, 1)},
        {"_id": ObjectId("6b2a6f4ee12a3ee847bdfef2"), "main_id": "tenant-1", "code": "branch_hebei", "name": "河北分公司", "status": "active", "parent_id": root_id, "created_at": datetime(2026, 1, 1, 0, 0, 1)},
        {"_id": ObjectId("6b2a6f4ee12a3ee847bdfef3"), "main_id": "tenant-1", "code": "hb_design_management", "name": "设计管理部", "status": "active", "parent_id": "6b2a6f4ee12a3ee847bdfef2", "created_at": datetime(2026, 1, 1, 0, 0, 2)},
        {"_id": ObjectId("6b2a6f4ee12a3ee847bdfef4"), "main_id": "tenant-1", "code": "hb_design_management_digital", "name": "数字化管理科", "status": "active", "parent_id": "6b2a6f4ee12a3ee847bdfef3", "created_at": datetime(2026, 1, 1, 0, 0, 3)},
    ]

    class Cursor:
        def sort(self, *_args):
            return self

        async def to_list(self, length=None):
            return rows

    class OrgUnits:
        def find(self, query, *_args):
            return Cursor()

    db = {
        "system_bootstrap": SimpleNamespace(find_one=AsyncMock(return_value={"completed": True, "main_id": "tenant-1", "org_name": "Test Org"})),
        "org_units": OrgUnits(),
    }
    departments = await list_public_departments(db)
    assert [item["name"] for item in departments] == ["企业总部", "河北分公司", "设计管理部", "数字化管理科"]
    assert [item["depth"] for item in departments] == [0, 1, 2, 3]
    assert [item["branch"] for item in departments] == ["企业总部", "河北分公司", "河北分公司", "河北分公司"]
    assert departments[3]["path"] == ["企业总部", "河北分公司", "设计管理部", "数字化管理科"]


def test_self_registration_rejects_duplicates_and_reserved_admin_and_rolls_back(monkeypatch):
    async def _scenario():
        await _run_duplicates_checks(monkeypatch)
    asyncio.run(_scenario())


async def _run_duplicates_checks(monkeypatch):
    monkeypatch.setattr(
        "app.services.password_email_recovery.is_email_recovery_enabled", AsyncMock(return_value=True)
    )
    db = fake_self_register_db()
    with pytest.raises(HTTPException) as err:
        await register_end_user(db, name="A", login_name="admin", password="long-password-123", security_questions=PAIRS)
    assert err.value.detail == "login_name_reserved"

    for kwargs, code in [
        ({"login_name": "ab", "email": "ab@example.com"}, "login_name_invalid"),
        ({"login_name": "okuser", "password": "short", "email": "okuser@example.com"}, "password_length_invalid"),
        ({"login_name": "okuser", "email": ""}, "email_required"),
        ({"login_name": "okuser", "email": "bad-email"}, "email_invalid"),
    ]:
        payload = {"name": "测试", "login_name": "okuser", "password": "long-password-123", "security_questions": PAIRS}
        payload.update(kwargs)
        with pytest.raises(HTTPException) as err:
            await register_end_user(db, **payload)
        assert err.value.detail == code

    intranet = await register_end_user(
        db, name="内网短域名", login_name="intranet1", password="long-password-123",
        security_questions=PAIRS, email="User1@Mail",
    )
    assert intranet["loginName"] == "intranet1"
    assert db["_state"]["users"][-1]["email"] == "user1@mail"

    count_before = len(db["_state"]["users"])
    db["end_user_org_relations"].insert_one = AsyncMock(side_effect=RuntimeError("relation failed"))
    with pytest.raises(RuntimeError):
        await register_end_user(db, name="回滚", login_name="rollback1", password="long-password-123", security_questions=PAIRS, email="rollback1@example.com")
    assert len(db["_state"]["users"]) == count_before


def test_self_registration_follows_email_service_switch(monkeypatch):
    asyncio.run(_follows_email_service_switch_scenario(monkeypatch))


async def _follows_email_service_switch_scenario(monkeypatch):
    enabled_mock = AsyncMock(return_value=True)
    monkeypatch.setattr("app.services.password_email_recovery.is_email_recovery_enabled", enabled_mock)

    # 邮件服务已启用：邮箱必填、密保可完全不传（隐藏密保字段）
    db = fake_self_register_db()
    result = await register_end_user(
        db, name="邮箱用户", login_name="mailuser1", password="password-12345", email="mail1@example.com"
    )
    assert result["loginName"] == "mailuser1"
    saved = db["_state"]["users"][0]
    assert saved["security_questions"] == [] and saved["email"] == "mail1@example.com"

    with pytest.raises(HTTPException) as err:
        await register_end_user(
            db, name="无邮箱", login_name="mailuser2", password="password-12345", email=""
        )
    assert err.value.detail == "email_required"

    # 邮件服务未启用：密保必填（自定义问题同样支持）、邮箱选填且空邮箱不参与唯一性查重
    enabled_mock.return_value = False
    with pytest.raises(HTTPException) as err:
        await register_end_user(
            db, name="无密保", login_name="secuser1", password="password-12345", security_questions=None, email=""
        )
    assert err.value.detail == "security_questions_count"

    custom_pairs = [
        {"question": "您就读的大学名称是？", "answer": "汕头大学"},
        {"question": "您的生日是几月几日？", "answer": "12月13日"},
    ]
    r1 = await register_end_user(
        db, name="员工一", login_name="secuser1", password="password-12345", security_questions=custom_pairs, email=""
    )
    r2 = await register_end_user(
        db, name="员工二", login_name="secuser2", password="password-12345", security_questions=custom_pairs, email=""
    )
    assert r1["loginName"] != r2["loginName"]
    assert db["_state"]["users"][-1]["email"] == ""
    assert db["_state"]["users"][-1]["security_questions"][0]["question"] == "您就读的大学名称是？"

    with pytest.raises(HTTPException) as err:
        await register_end_user(
            db, name="错邮箱", login_name="secuser3", password="password-12345", security_questions=custom_pairs, email="not-an-email"
        )
    assert err.value.detail == "email_invalid"


def test_endpoint_validation_and_auth_boundaries(monkeypatch):
    patch_registration_mode(monkeypatch)
    app = FastAPI()
    app.include_router(endpoint.router)
    with TestClient(app) as client:
        base = {"name": "张三", "loginName": "zhangsan", "password": "password-12345", "email": "zs@example.com", "securityQuestions": PAIRS}
        assert client.post("/auth/register", json={**base, "mainId": "evil"}).status_code == 422
        assert client.post("/auth/register", json={**base, "password": "short"}).status_code == 422
        assert client.post("/auth/register", json={**base, "securityQuestions": PAIRS[:1]}).status_code == 422
        assert client.post("/auth/register", json={k: v for k, v in base.items() if k != "name"}).status_code == 422
        assert client.get("/auth/security-questions").status_code == 401
        assert client.put("/auth/security-questions", json={"currentPassword": "x", "securityQuestions": PAIRS}).status_code == 401

    monkeypatch.setattr(endpoint, "resolve_session_user", AsyncMock(return_value={"user": {"_id": ObjectId(), "login_name": "a"}}))
    monkeypatch.setattr(endpoint, "get_db", lambda: object())
    monkeypatch.setattr(endpoint, "update_security_questions_for_user", AsyncMock(return_value=None))
    with TestClient(app) as client:
        resp = client.put(
            "/auth/security-questions",
            json={"currentPassword": "password-12345", "securityQuestions": PAIRS},
            headers={"Authorization": "Bearer u.token"},
        )
        assert resp.status_code == 200 and resp.json()["data"]["configured"] is True


def test_registration_departments_endpoint_lists_active_departments(monkeypatch):
    root_id = "6b2a6f4ee12a3ee847bdfef1"
    rows = [
        {"_id": ObjectId(root_id), "main_id": "tenant-1", "code": "root", "name": "企业总部", "status": "active", "parent_id": None, "created_at": datetime(2026, 1, 1)},
        {"_id": ObjectId("6b2a6f4ee12a3ee847bdfef2"), "main_id": "tenant-1", "code": "branch_hebei", "name": "河北分公司", "status": "active", "parent_id": root_id, "created_at": datetime(2026, 1, 1, 0, 0, 1)},
    ]

    class Cursor:
        def sort(self, *_args):
            return self

        async def to_list(self, length=None):
            return rows

    class OrgUnits:
        def find(self, query, *_args):
            return Cursor()

    class Bootstrap:
        async def find_one(self, *_args):
            return {"completed": True, "main_id": "tenant-1", "org_name": "Test Org"}

    fake_db = {"system_bootstrap": Bootstrap(), "org_units": OrgUnits()}
    monkeypatch.setattr(endpoint, "get_db", lambda: fake_db)
    patch_registration_mode(monkeypatch)
    app = FastAPI()
    app.include_router(endpoint.router)
    with TestClient(app) as client:
        resp = client.get("/auth/register/departments")
        assert resp.status_code == 200
        items = resp.json()["data"]["departments"]
        assert [item["name"] for item in items] == ["企业总部", "河北分公司"]
        assert items[1]["path"] == ["企业总部", "河北分公司"]


def test_self_registration_endpoints_denied_in_invite_mode(monkeypatch):
    patch_registration_mode(monkeypatch, "invite")
    app = FastAPI()
    app.include_router(endpoint.router)
    with TestClient(app) as client:
        dept_resp = client.get("/auth/register/departments")
        assert dept_resp.status_code == 403
        assert dept_resp.json()["detail"] == "self_registration_disabled"
        reg_resp = client.post(
            "/auth/register",
            json={
                "name": "张三",
                "loginName": "zhangsan",
                "password": "password-12345",
                "email": "zhangsan@example.com",
                "securityQuestions": PAIRS,
            },
        )
        assert reg_resp.status_code == 403
        assert reg_resp.json()["detail"] == "self_registration_disabled"
