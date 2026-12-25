import asyncio

from app.services.personal_knowledge import artifact_ingest as ingest


def _matches(row, query):
    for key, value in query.items():
        current = row.get(key)
        if isinstance(value, dict):
            allowed = value.get("$in")
            if allowed is not None and current not in allowed:
                return False
        elif current != value:
            return False
    return True


class _Cursor:
    def __init__(self, rows):
        self.rows = rows

    async def to_list(self, length=None):
        return list(self.rows)


class _Collection:
    def __init__(self, rows=None):
        self.rows = list(rows or [])
        self.inserts = 0

    def find(self, query):
        return _Cursor([row for row in self.rows if _matches(row, query)])

    async def find_one(self, query, projection=None):
        return next((row for row in self.rows if _matches(row, query)), None)

    async def insert_one(self, row):
        if any(existing.get("_id") == row.get("_id") for existing in self.rows):
            raise RuntimeError("duplicate key")
        self.inserts += 1
        self.rows.append(dict(row))

    async def update_one(self, query, update):
        for row in self.rows:
            if _matches(row, query):
                row.update(update.get("$set") or {})
                return


class _Database:
    def __init__(self, resources=None, directories=None):
        self.personal_knowledge_directories = _Collection(directories)
        self.knowledge_resources = _Collection(resources)

    def __getitem__(self, name):
        return getattr(self, name)


class _Storage:
    def read_bytes(self, object_path):
        return f"bytes:{object_path}".encode()


class _FakeService:
    def __init__(self):
        self.created = []
        self.uploaded = []
        self.failures = []

    async def create_resource(self, **kwargs):
        resource = {"_id": f"res-{len(self.created) + 1}", **kwargs}
        self.created.append(resource)
        return resource

    async def mark_upload(self, *, resource_id, document=None, error=""):
        if error:
            self.failures.append((resource_id, error))
        else:
            self.uploaded.append((resource_id, document))


def test_ensure_conversation_artifact_directory_is_idempotent(monkeypatch):
    db = _Database()
    monkeypatch.setattr(ingest, "get_db", lambda: db)

    async def run():
        first = await ingest.ensure_conversation_artifact_directory(main_id="tenant", owner_user_id="user")
        second = await ingest.ensure_conversation_artifact_directory(main_id="tenant", owner_user_id="user")
        return first, second

    first, second = asyncio.run(run())
    expected = f"tenant:{ingest.CONVERSATION_ARTIFACT_DIRECTORY_KEY}:user"
    assert first == second == expected
    collection = db.personal_knowledge_directories
    assert collection.inserts == 1
    assert [row["_id"] for row in collection.rows] == [expected]
    assert collection.rows[0]["name"] == "对话产物"
    assert collection.rows[0]["system_key"] == ingest.CONVERSATION_ARTIFACT_DIRECTORY_KEY


def test_ingest_skips_unsupported_and_already_archived_paths(monkeypatch):
    db = _Database(resources=[
        {"_id": "old", "main_id": "tenant", "owner_user_id": "user",
         "source_object_path": "user/old.pdf", "deleted_at": None},
    ])
    service = _FakeService()

    async def upload(**kwargs):
        return {"id": "doc-1", "status": "pending_parse"}

    monkeypatch.setattr(ingest, "get_db", lambda: db)
    monkeypatch.setattr(ingest, "ObjectStorageClient", _Storage)
    monkeypatch.setattr(ingest, "PersonalKnowledgeService", lambda: service)
    monkeypatch.setattr(ingest.knowledge_lifecycle_client, "upload", upload)

    documents = [
        {"object_path": "user/report.docx", "filename": "report.docx"},
        {"object_path": "user/report.docx", "filename": "report.docx"},
        {"object_path": "user/script.py", "filename": "script.py"},
        {"object_path": "user/old.pdf", "filename": "old.pdf"},
        {"object_path": "user/secret.txt", "filename": "secret.txt", "visibility": "internal"},
        {"object_path": "", "filename": "nameless.txt"},
    ]

    async def run():
        return await ingest.ingest_turn_artifacts(
            binding={"tenant_id": "tenant", "user_id": "user", "conversation_id": "session"},
            message_id="message",
            documents=documents,
        )

    assert asyncio.run(run()) == 1
    assert [item["source_object_path"] for item in service.created] == ["user/report.docx"]
    assert service.created[0]["directory_id"] == f"tenant:{ingest.CONVERSATION_ARTIFACT_DIRECTORY_KEY}:user"
    assert service.created[0]["name"] == "report"
    assert service.created[0]["source"] == "conversation"
    assert len(service.uploaded) == 1
    assert service.failures == []


def test_ingest_marks_resource_failed_without_raising(monkeypatch):
    db = _Database()
    service = _FakeService()

    async def upload(**kwargs):
        raise RuntimeError("lifecycle unavailable")

    monkeypatch.setattr(ingest, "get_db", lambda: db)
    monkeypatch.setattr(ingest, "ObjectStorageClient", _Storage)
    monkeypatch.setattr(ingest, "PersonalKnowledgeService", lambda: service)
    monkeypatch.setattr(ingest.knowledge_lifecycle_client, "upload", upload)

    async def run():
        return await ingest.ingest_turn_artifacts(
            binding={"tenant_id": "tenant", "user_id": "user", "conversation_id": "session"},
            message_id="message",
            documents=[{"object_path": "user/slides.pptx", "filename": "slides.pptx"}],
        )

    assert asyncio.run(run()) == 0
    assert [item["source_object_path"] for item in service.created] == ["user/slides.pptx"]
    assert len(service.failures) == 1
    assert service.failures[0][0] == "res-1"
    assert "lifecycle unavailable" in service.failures[0][1]
