import asyncio
from pathlib import Path

from app.services import department_seed


class _Cursor:
    def __init__(self, rows):
        self.rows = rows

    async def to_list(self, length=None):
        return self.rows


class _Collection:
    def __init__(self, rows=None):
        self.rows = rows if rows is not None else []
        self.audit = []

    def find(self, query):
        return _Cursor(list(self.rows))

    async def find_one(self, query):
        return next((row for row in self.rows if all(row.get(k) == v for k, v in query.items())), None)

    async def insert_one(self, document):
        self.rows.append(document)

    async def update_one(self, query, values, upsert=False):
        row = await self.find_one(query)
        if row:
            row.update(values.get("$set", {}))
        elif upsert:
            self.rows.append({"_id": query["_id"], **values.get("$set", {})})

    async def delete_many(self, query):
        ids = set(query["_id"]["$in"])
        self.rows = [row for row in self.rows if row.get("_id") not in ids]


class _Database:
    def __init__(self, root_name="河北分公司"):
        self.departments = _Collection([{"_id": "root", "main_id": "t1", "code": "root", "name": root_name, "path_names": [], "path_ids": []}])
        self.system_settings = _Collection()
        self.audit_logs = _Collection()

    def __getitem__(self, name):
        return {"org_units": self.departments, "system_settings": self.system_settings, "audit_logs": self.audit_logs}[name]


def test_seed_departments_is_idempotent(monkeypatch, tmp_path):
    seed = tmp_path / "departments.xlsx"
    seed.write_bytes(Path("C:/Work/自建工作/movo/华数智能平台更新/部门种子.xlsx").read_bytes())
    monkeypatch.setenv(department_seed.SEED_FILE_ENV, str(seed))
    db = _Database()
    monkeypatch.setattr(department_seed, "get_db", lambda: db)
    first = asyncio.run(department_seed.seed_departments_for_tenant("t1"))
    assert first["created"] == 53
    assert first["skipped"] == 0
    second = asyncio.run(department_seed.seed_departments_for_tenant("t1"))
    assert second["created"] == 0
    assert second["reason"] == "already_applied"
    assert len(db.departments.rows) == 54
