from __future__ import annotations

import asyncio
import copy
import re
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any

import pytest
from bson import ObjectId
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.endpoints import password_email_recovery as endpoint
from app.core.end_user_auth import hash_password, verify_password
from app.services import password_email_recovery as svc
from app.services.mailer import MailDeliveryError, mask_email


def _matches_value(value: Any, condition: Any) -> bool:
    if isinstance(condition, dict):
        for op, expected in condition.items():
            if op == "$in":
                if value not in expected:
                    return False
            elif op == "$nin":
                if value in expected:
                    return False
            elif op == "$ne":
                if value == expected:
                    return False
            elif op == "$lt":
                if value is None or value >= expected:
                    return False
            elif op == "$lte":
                if value is None or value > expected:
                    return False
            elif op == "$gt":
                if value is None or value <= expected:
                    return False
            elif op == "$gte":
                if value is None or value < expected:
                    return False
            elif op == "$exists":
                exists = value is not None
                if exists != expected:
                    return False
            else:
                raise AssertionError(f"unsupported operator {op}")
        return True
    if isinstance(condition, re.Pattern):
        return isinstance(value, str) and bool(condition.search(value))
    if condition is None:
        return value is None
    return value == condition


def _matches(row: dict[str, Any], query: dict[str, Any]) -> bool:
    for key, condition in query.items():
        if key == "$or":
            if not any(_matches(row, sub) for sub in condition):
                return False
            continue
        if key == "$and":
            if not all(_matches(row, sub) for sub in condition):
                return False
            continue
        if not _matches_value(row.get(key), condition):
            return False
    return True


class FakeCollection:
    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.lock = asyncio.Lock()

    def _filtered(self, query: dict[str, Any]) -> list[dict[str, Any]]:
        return [row for row in self.rows if _matches(row, query)]

    def _apply_update(self, row: dict[str, Any], update: dict[str, Any]) -> None:
        for key, value in update.get("$set", {}).items():
            row[key] = value
        for key in update.get("$unset", {}):
            row.pop(key, None)
        for key, delta in update.get("$inc", {}).items():
            row[key] = int(row.get(key) or 0) + delta

    async def insert_one(self, doc: dict[str, Any]):
        if "_id" not in doc:
            doc = {**doc, "_id": ObjectId()}
        self.rows.append(copy.deepcopy(doc))
        return SimpleNamespace(inserted_id=doc["_id"])

    async def find_one(self, query: dict[str, Any], *_args, sort=None, **_kwargs):
        rows = self._filtered(query)
        if sort:
            for field, direction in reversed(sort):
                rows.sort(key=lambda r: (r.get(field) is None, r.get(field)), reverse=direction < 0)
        return copy.deepcopy(rows[0]) if rows else None

    def find(self, query: dict[str, Any], *_args):
        collection = self

        class Cursor:
            def __init__(self):
                self._rows = collection._filtered(query)
                self._sort = None
                self._limit = None

            def sort(self, spec, *args):
                self._sort = spec if isinstance(spec, list) else [(spec, args[0] if args else 1)]
                return self

            def limit(self, n):
                self._limit = n
                return self

            async def to_list(self, length=None):
                rows = list(self._rows)
                if self._sort:
                    for field, direction in reversed(self._sort):
                        rows.sort(key=lambda r: (r.get(field) is None, r.get(field)), reverse=direction < 0)
                if self._limit is not None:
                    rows = rows[: self._limit]
                if length is not None:
                    rows = rows[:length]
                return copy.deepcopy(rows)

        return Cursor()

    async def count_documents(self, query: dict[str, Any]) -> int:
        return len(self._filtered(query))

    async def delete_one(self, query: dict[str, Any]):
        before = len(self.rows)
        self.rows = [row for row in self.rows if not _matches(row, query)]
        return SimpleNamespace(deleted_count=before - len(self.rows))

    async def update_one(self, query: dict[str, Any], update: dict[str, Any]):
        async with self.lock:
            for row in self.rows:
                if _matches(row, query):
                    self._apply_update(row, update)
                    return SimpleNamespace(matched_count=1, modified_count=1)
        return SimpleNamespace(matched_count=0, modified_count=0)

    async def update_many(self, query: dict[str, Any], update: dict[str, Any]):
        count = 0
        for row in self.rows:
            if _matches(row, query):
                self._apply_update(row, update)
                count += 1
        return SimpleNamespace(matched_count=count, modified_count=count)

    async def find_one_and_update(self, query: dict[str, Any], update: dict[str, Any], return_document=None):
        async with self.lock:
            for row in self.rows:
                if _matches(row, query):
                    before = copy.deepcopy(row)
                    self._apply_update(row, update)
                    from pymongo import ReturnDocument
                    return row if return_document == ReturnDocument.AFTER else before
        return None

    async def create_index(self, *_args, **_kwargs):
        return "idx"


class FakeDB(dict):
    def __init__(self):
        super().__init__()
        self._cols: dict[str, FakeCollection] = {}

    def __getitem__(self, name: str):
        if name not in self._cols:
            self._cols[name] = FakeCollection()
        return self._cols[name]


def _user(username: str, email: str, main_id: str = "tenant-1", password: str = "old-password-123") -> dict[str, Any]:
    ph, ps = hash_password(password)
    return {
        "_id": ObjectId(),
        "main_id": main_id,
        "status": "active",
        "source": "local",
        "login_name": username,
        "email": email,
        "name": username,
        "password_hash": ph,
        "password_salt": ps,
    }


def _setup(monkeypatch) -> tuple[FakeDB, list[dict[str, Any]]]:
    db = FakeDB()
    sent: list[dict[str, Any]] = []

    db["system_bootstrap"].rows.append({"_id": "singleton", "completed": True, "main_id": "tenant-1", "org_name": "内网测试"})
    db["mail_settings"].rows.append({
        "main_id": "tenant-1", "enabled": True, "host": "127.0.0.1", "port": 1025,
        "security": "none", "from_email": "noreply@corp.local", "from_name": "内网门户",
        "code_ttl_seconds": 600,
    })

    real_smtp_cfg = svc.build_smtp_runtime_config

    async def fake_send_email(config, *, to_email, subject, text_body, html_body=None):
        sent.append({"to": to_email, "subject": subject, "text": text_body, "html": html_body})

    monkeypatch.setattr(svc, "send_email", fake_send_email)
    monkeypatch.setattr(svc, "build_smtp_runtime_config", lambda doc: {"from_name": doc.get("from_name") or "", "host": doc.get("host")})
    _ = real_smtp_cfg
    from app.services.rate_limit import reset_rate_limits_for_tests
    reset_rate_limits_for_tests()
    return db, sent


def _extract_code(sent: list[dict[str, Any]], index: int = -1) -> str:
    match = re.search(r"本次验证码：(\d{6})", sent[index]["text"])
    assert match, sent[index]["text"]
    return match.group(1)


@pytest.mark.asyncio
async def test_email_recovery_happy_path_revokes_sessions(monkeypatch):
    db, sent = _setup(monkeypatch)
    user = _user("zhangsan", "ZhangSan@Corp.local")  # stored with uppercase to verify case-insensitive match
    await db["end_users"].insert_one(user)
    await db["end_user_sessions"].insert_one({"user_id": str(user["_id"]), "status": "active"})

    result = await svc.send_email_reset_code(db, "zhangsan")
    assert result["maskedEmail"] == mask_email("zhangsan@corp.local")
    assert sent[0]["to"] == "zhangsan@corp.local"

    code = _extract_code(sent)
    # Stored hash is HMAC, not plain sha256 and never plain code.
    stored = db[svc.CHALLENGE_COLLECTION].rows[0]
    assert code not in str(stored)

    done = await svc.reset_password_by_email_code(db, "zhangsan", code, "new-password-456")
    assert done["loginName"] == "zhangsan"
    updated = db["end_users"].rows[0]
    assert verify_password("new-password-456", updated["password_hash"], updated["password_salt"])
    assert db["end_user_sessions"].rows[0]["status"] == "revoked"

    # Replaying the same code must fail.
    with pytest.raises(Exception) as err:
        await svc.reset_password_by_email_code(db, "zhangsan", code, "another-pass-789")
    assert err.value.detail == "email_code_invalid"


@pytest.mark.asyncio
async def test_concurrent_same_code_only_succeeds_once(monkeypatch):
    db, sent = _setup(monkeypatch)
    await db["end_users"].insert_one(_user("lisi", "lisi@corp.local"))
    await svc.send_email_reset_code(db, "lisi")
    code = _extract_code(sent)

    results = await asyncio.gather(
        svc.reset_password_by_email_code(db, "lisi", code, "password-a-12345"),
        svc.reset_password_by_email_code(db, "lisi", code, "password-b-12345"),
        return_exceptions=True,
    )
    ok = [item for item in results if not isinstance(item, Exception)]
    assert len(ok) == 1, results


@pytest.mark.asyncio
async def test_wrong_attempts_lock_after_five_and_cooldown_blocks_spam(monkeypatch):
    db, sent = _setup(monkeypatch)
    await db["end_users"].insert_one(_user("wangwu", "wangwu@corp.local"))
    await svc.send_email_reset_code(db, "wangwu")

    with pytest.raises(Exception) as err:
        await svc.send_email_reset_code(db, "wangwu")
    assert err.value.detail == "email_code_cooldown"

    real_code = _extract_code(sent)
    wrong = "000000" if real_code != "000000" else "111111"
    for _ in range(4):
        with pytest.raises(Exception) as err:
            await svc.reset_password_by_email_code(db, "wangwu", wrong, "new-password-456")
        assert err.value.detail == "email_code_invalid"
    with pytest.raises(Exception) as err:
        await svc.reset_password_by_email_code(db, "wangwu", wrong, "new-password-456")
    assert err.value.detail == "email_code_attempts_exceeded"
    with pytest.raises(Exception) as err:
        await svc.reset_password_by_email_code(db, "wangwu", real_code, "new-password-456")
    assert err.value.detail == "email_code_attempts_exceeded"


@pytest.mark.asyncio
async def test_resend_supersedes_old_code_and_expiry(monkeypatch):
    db, sent = _setup(monkeypatch)
    await db["end_users"].insert_one(_user("zhaoliu", "zhaoliu@corp.local"))
    await svc.send_email_reset_code(db, "zhaoliu")
    first = _extract_code(sent)

    # Age the previous send past cooldown.
    for row in db[svc.CHALLENGE_COLLECTION].rows:
        row["created_at"] = datetime.utcnow() - timedelta(minutes=5)
        row["expires_at"] = datetime.utcnow() - timedelta(minutes=1)

    with pytest.raises(Exception) as err:
        await svc.reset_password_by_email_code(db, "zhaoliu", first, "new-password-456")
    assert err.value.detail == "email_code_expired"

    await svc.send_email_reset_code(db, "zhaoliu")
    second = _extract_code(sent)
    assert second != first
    # First is superseded even before its expiry.
    with pytest.raises(Exception):
        await svc.reset_password_by_email_code(db, "zhaoliu", first, "new-password-456")
    done = await svc.reset_password_by_email_code(db, "zhaoliu", second, "new-password-456")
    assert done["loginName"] == "zhaoliu"


@pytest.mark.asyncio
async def test_clear_error_messages_for_missing_account_email_and_disabled(monkeypatch):
    db, sent = _setup(monkeypatch)
    with pytest.raises(Exception) as err:
        await svc.send_email_reset_code(db, "nobody")
    assert err.value.detail == "recovery_account_not_found"

    await db["end_users"].insert_one(_user("noemail", ""))
    with pytest.raises(Exception) as err:
        await svc.send_email_reset_code(db, "noemail")
    assert err.value.detail == "recovery_email_missing"

    # Disabled SMTP -> explicit disabled error
    db["mail_settings"].rows[0]["enabled"] = False
    await db["end_users"].insert_one(_user("hasemail", "a@corp.local"))
    with pytest.raises(Exception) as err:
        await svc.send_email_reset_code(db, "hasemail")
    assert err.value.detail == "email_recovery_disabled"
    assert await svc.is_email_recovery_enabled(db) is False
    db["mail_settings"].rows[0]["enabled"] = True
    assert await svc.is_email_recovery_enabled(db) is True


@pytest.mark.asyncio
async def test_cross_tenant_isolation_and_send_failure_cleanup(monkeypatch):
    db, sent = _setup(monkeypatch)
    await db["end_users"].insert_one(_user("other", "other@corp.local", main_id="tenant-2"))

    # tenant-1 resolved via bootstrap cannot reset tenant-2's user.
    with pytest.raises(Exception) as err:
        await svc.send_email_reset_code(db, "other")
    assert err.value.detail == "recovery_account_not_found"

    await db["end_users"].insert_one(_user("okuser", "ok@corp.local", main_id="tenant-1"))

    async def failing_send(*_args, **_kwargs):
        raise MailDeliveryError("connect", "refused")

    monkeypatch.setattr(svc, "send_email", failing_send)
    with pytest.raises(Exception) as err:
        await svc.send_email_reset_code(db, "okuser")
    assert err.value.detail == "mail_service_unavailable"
    assert db[svc.CHALLENGE_COLLECTION].rows == []


@pytest.mark.asyncio
async def test_unchanged_password_does_not_consume_code(monkeypatch):
    db, sent = _setup(monkeypatch)
    await db["end_users"].insert_one(_user("chenqi", "chenqi@corp.local", password="old-password-123"))
    await svc.send_email_reset_code(db, "chenqi")
    code = _extract_code(sent)

    with pytest.raises(Exception) as err:
        await svc.reset_password_by_email_code(db, "chenqi", code, "old-password-123")
    assert err.value.detail == "password_unchanged"

    done = await svc.reset_password_by_email_code(db, "chenqi", code, "brand-new-pass-99")
    assert done["loginName"] == "chenqi"


def test_http_endpoints_happy_and_rate_limited(monkeypatch):
    from app.services.rate_limit import reset_rate_limits_for_tests
    reset_rate_limits_for_tests()
    monkeypatch.setattr(endpoint, "get_db", lambda: object())
    monkeypatch.setattr(endpoint, "send_email_reset_code", lambda *a, **kw: asyncio.sleep(0, result={"sent": True, "maskedEmail": "z***g@a.local"}))

    app = FastAPI()
    app.include_router(endpoint.router)
    with TestClient(app) as client:
        resp = client.post("/auth/password/forgot/email/send", json={"identity": "zhangsan"})
        assert resp.status_code == 200 and resp.json()["data"]["sent"] is True
        assert client.post("/auth/password/forgot/email/send", json={"identity": "a", "extra": 1}).status_code == 422

        # Trigger IP rate limit (8/min).
        codes = [client.post("/auth/password/forgot/email/send", json={"identity": f"user-{i}"}).status_code for i in range(10)]
        assert 429 in codes

        reset_resp = client.post("/auth/password/forgot/email/reset", json={"identity": "x", "code": "1", "newPassword": "short"})
        assert reset_resp.status_code == 422