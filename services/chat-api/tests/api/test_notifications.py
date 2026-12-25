import datetime

import pytest
from bson import ObjectId

from app.api.endpoints import notifications
from app.services import notification_receipts


class _Cursor:
    def __init__(self, rows):
        self.rows = rows

    def sort(self, spec):
        return self

    async def to_list(self, length):
        return self.rows[:length]


class _Collection:
    def __init__(self, rows):
        self.rows = rows

    def find(self, query):
        return _Cursor([row for row in self.rows if row.get("enabled") is True])


class _Database:
    def __init__(self, rows):
        self.rows = rows

    def __getitem__(self, name):
        return _Collection(self.rows)


@pytest.mark.asyncio
async def test_active_notifications_filter_audience_and_window(monkeypatch):
    now = datetime.datetime.now(datetime.timezone.utc)
    past = (now - datetime.timedelta(hours=1)).isoformat()
    future = (now + datetime.timedelta(hours=1)).isoformat()
    rows = [
        {"_id": "all", "title": "Release", "body": "v1", "kind": "release", "audience": "all", "enabled": True, "startsAt": past, "endsAt": future},
        {"_id": "users", "title": "Users", "body": "v2", "kind": "info", "audience": "users", "enabled": True},
        {"_id": "admins", "title": "Admins", "body": "v3", "kind": "warning", "audience": "admins", "enabled": True},
        {"_id": "future", "title": "Future", "body": "v4", "kind": "info", "audience": "all", "enabled": True, "startsAt": future},
        {"_id": "disabled", "title": "Off", "body": "v5", "kind": "info", "audience": "all", "enabled": False},
    ]
    monkeypatch.setattr(notifications, "get_db", lambda: _Database(rows))

    result = await notifications.active_notifications(audience="users")
    assert {item["id"] for item in result["items"]} == {"all", "users"}
    assert result["serverVersion"] == ""

    admin_result = await notifications.active_notifications(audience="admins")
    assert {item["id"] for item in admin_result["items"]} == {"all", "admins"}

    history = await notifications.active_notifications(audience="users", history=True)
    assert {item["id"] for item in history["items"]} == {"all", "users", "future"}


class _ReceiptCollection:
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
        self.rows[key] = {**doc, "_id": key}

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


class _ReceiptDatabase:
    def __init__(self):
        self.collections = {}

    def __getitem__(self, name):
        return self.collections.setdefault(name, _ReceiptCollection())


@pytest.mark.asyncio
async def test_receipts_mark_seen_and_ack():
    db = _ReceiptDatabase()
    notice_id = ObjectId()
    await db["system_notifications"].insert_one({"_id": notice_id, "title": "M"})

    seen = await notification_receipts.mark_receipt(
        db, str(notice_id), user_id="u1", main_id="10001",
        username="alice", name="Alice", acknowledge=False,
    )
    assert seen["seenAt"] and not seen["acknowledgedAt"]

    acked = await notification_receipts.mark_receipt(
        db, str(notice_id), user_id="u1", main_id="10001",
        username="alice", name="Alice", acknowledge=True,
    )
    assert acked["seenAt"] == seen["seenAt"]
    assert acked["acknowledgedAt"]

    receipts = await notification_receipts.user_receipts(db, "u1")
    assert receipts == {"seenIds": [str(notice_id)], "ackIds": [str(notice_id)]}
    assert await notification_receipts.user_receipts(db, "u2") == {"seenIds": [], "ackIds": []}


@pytest.mark.asyncio
async def test_receipts_reject_unknown_notification():
    db = _ReceiptDatabase()
    with pytest.raises(notifications.HTTPException) as exc:
        await notification_receipts.mark_receipt(
            db, str(ObjectId()), user_id="u1", main_id="10001",
            username="alice", name="Alice", acknowledge=True,
        )
    assert exc.value.status_code == 404
