import asyncio
import datetime

import pytest
from bson import ObjectId
from fastapi import HTTPException

from app.core import notifications
from app.services import notification_receipts


class _Cursor:
    def __init__(self, rows):
        self.rows = rows

    def sort(self, spec):
        for key, direction in reversed(spec):
            self.rows.sort(key=lambda row: bool(row.get(key)), reverse=direction < 0)
        return self

    async def to_list(self, length):
        return self.rows[:length]


class _Collection:
    def __init__(self):
        self.rows = {}

    def _matches(self, row, query):
        for key, expected in query.items():
            value = row.get(key)
            if expected is None:
                if value is not None:
                    return False
            elif value != expected:
                return False
        return True

    async def insert_one(self, doc):
        key = doc.get("_id") or ObjectId()
        stored = {**doc, "_id": key}
        self.rows[key] = stored

        class _Result:
            inserted_id = key

        return _Result()

    async def find_one(self, query, projection=None):
        for row in self.rows.values():
            if self._matches(row, query):
                return row
        return None

    def find(self, query, projection=None):
        return _Cursor([row for row in self.rows.values() if self._matches(row, query)])

    async def update_one(self, query, values, upsert=False):
        target = None
        for row in self.rows.values():
            if self._matches(row, query):
                target = row
                break
        if target is None:
            if not upsert:
                return
            base = {k: v for k, v in query.items() if not isinstance(v, dict)}
            key = base.pop("_id", ObjectId())
            target = {"_id": key, **base, **values.get("$setOnInsert", {})}
            self.rows[key] = target
        target.update(values.get("$set", {}))

    async def delete_one(self, query):
        for key, row in list(self.rows.items()):
            if self._matches(row, query):
                del self.rows[key]
                return type("Result", (), {"deleted_count": 1})()
        return type("Result", (), {"deleted_count": 0})()

    async def create_index(self, *args, **kwargs):
        return None


class _Database:
    def __init__(self):
        self.collections = {}

    def __getitem__(self, name):
        return self.collections.setdefault(name, _Collection())


def _payload(**overrides):
    return {"title": "System maintenance", "body": "Service will restart at 22:00", "kind": "maintenance", **overrides}


@pytest.mark.asyncio
async def test_create_and_active_filtering():
    db = _Database()
    created = await notifications.create_notification(db, _payload(), created_by="admin")
    assert created["title"] == "System maintenance"
    active = await notifications.active_notifications(db, audience="users")
    assert [item["id"] for item in active] == [created["id"]]

    await notifications.create_notification(db, _payload(title="Admins only", audience="admins"), created_by="admin")
    assert len(await notifications.active_notifications(db, audience="users")) == 1
    assert len(await notifications.active_notifications(db, audience="admins")) == 2


@pytest.mark.asyncio
async def test_time_window_and_enabled():
    db = _Database()
    now = datetime.datetime.now(datetime.timezone.utc)
    past = (now - datetime.timedelta(hours=2)).isoformat()
    future = (now + datetime.timedelta(hours=2)).isoformat()
    await notifications.create_notification(db, _payload(startsAt=future), created_by="admin")
    assert await notifications.active_notifications(db, audience="users") == []

    await notifications.create_notification(db, _payload(title="Expired", endsAt=past), created_by="admin")
    assert await notifications.active_notifications(db, audience="users") == []

    item = await notifications.create_notification(
        db, _payload(title="Live", startsAt=past, endsAt=future), created_by="admin"
    )
    assert len(await notifications.active_notifications(db, audience="users")) == 1

    await notifications.update_notification(db, item["id"], {"enabled": False})
    assert await notifications.active_notifications(db, audience="users") == []


def test_invalid_payloads_rejected():
    with pytest.raises(HTTPException) as exc:
        notifications.normalize_payload(_payload(kind="unknown"))
    assert exc.value.status_code == 400
    with pytest.raises(HTTPException) as exc:
        notifications.normalize_payload(_payload(audience="guests"))
    assert exc.value.status_code == 400
    now = datetime.datetime.now(datetime.timezone.utc)
    with pytest.raises(HTTPException) as exc:
        notifications.normalize_payload(
            _payload(
                startsAt=(now + datetime.timedelta(hours=2)).isoformat(),
                endsAt=(now + datetime.timedelta(hours=1)).isoformat(),
            )
        )
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_delete_notification():
    db = _Database()
    created = await notifications.create_notification(db, _payload(), created_by="admin")
    await notifications.delete_notification(db, created["id"])
    assert await notifications.list_notifications(db) == []


def _seed_people(db):
    alice_id = ObjectId()
    bob_id = ObjectId()
    db["end_users"].rows[alice_id] = {
        "_id": alice_id, "main_id": "10001", "status": "active", "login_name": "alice", "name": "Alice",
    }
    db["end_users"].rows[bob_id] = {
        "_id": bob_id, "main_id": "10001", "status": "active", "login_name": "bob", "name": "Bob",
    }
    return db["end_users"].rows[alice_id], db["end_users"].rows[bob_id]


@pytest.mark.asyncio
async def test_receipts_and_audience_stats():
    db = _Database()
    alice, bob = _seed_people(db)
    created = await notifications.create_notification(db, _payload(audience="users"), created_by="admin")

    seen = await notification_receipts.mark_receipt(
        db, created["id"], user_id=str(alice["_id"]), main_id="10001",
        username="alice", name="Alice", acknowledge=False,
    )
    assert seen["seenAt"] and not seen["acknowledgedAt"]

    stats = await notification_receipts.notification_stats(db, [created], main_id="10001")
    assert stats[created["id"]] == {"totalUsers": 2, "seenCount": 1, "ackCount": 0, "unseenCount": 1}

    acked = await notification_receipts.mark_receipt(
        db, created["id"], user_id=str(alice["_id"]), main_id="10001",
        username="alice", name="Alice", acknowledge=True,
    )
    assert acked["seenAt"] == seen["seenAt"]
    assert acked["acknowledgedAt"]

    receipts = await notification_receipts.user_receipts(db, str(alice["_id"]))
    assert receipts["ackIds"] == [created["id"]]
    assert await notification_receipts.user_receipts(db, str(bob["_id"])) == {"seenIds": [], "ackIds": []}

    recipients = await notification_receipts.notification_recipients(db, created, main_id="10001")
    assert recipients["stats"] == {"totalUsers": 2, "seenCount": 1, "ackCount": 1, "unseenCount": 1}
    assert [item["username"] for item in recipients["acknowledged"]] == ["alice"]
    assert [item["username"] for item in recipients["unseen"]] == ["bob"]


@pytest.mark.asyncio
async def test_receipt_rejects_missing_notification():
    with pytest.raises(HTTPException) as exc:
        await notification_receipts.mark_receipt(
            _Database(), str(ObjectId()), user_id="u1", main_id="10001",
            username="u1", name="User", acknowledge=True,
        )
    assert exc.value.status_code == 404
