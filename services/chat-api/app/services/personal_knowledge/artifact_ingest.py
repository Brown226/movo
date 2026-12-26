"""Best-effort archiving of completed chat turn deliverables into personal knowledge."""

from __future__ import annotations

import datetime
import io
import logging
from pathlib import Path
from typing import Any

from starlette.datastructures import Headers, UploadFile

from app.core.db import get_db
from app.core.tenant import resolve_main_id
from app.services.personal_knowledge.access import RESOURCE_COLLECTION
from app.services.personal_knowledge.lifecycle_client import knowledge_lifecycle_client
from app.services import user_space_service
from app.services.personal_knowledge.service import (
    CONVERSATION_ARTIFACT_DIRECTORY_KEY,
    DIRECTORY_COLLECTION,
    PersonalKnowledgeService,
)
from app.utils.object_storage import ObjectStorageClient

logger = logging.getLogger(__name__)

SUPPORTED_SUFFIXES = {
    ".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx",
    ".md", ".txt", ".csv", ".tsv", ".html", ".htm",
}
MAX_ARTIFACT_BYTES = 200 * 1024 * 1024


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


async def ensure_conversation_artifact_directory(*, main_id: str, owner_user_id: str) -> str:
    tenant_id = resolve_main_id(main_id)
    owner = str(owner_user_id)
    directory_id = f"{tenant_id}:{CONVERSATION_ARTIFACT_DIRECTORY_KEY}:{owner}"
    collection = get_db()[DIRECTORY_COLLECTION]
    row = await collection.find_one({"_id": directory_id, "deleted_at": None})
    if row is not None:
        return directory_id
    now = _now()
    deleted = await collection.find_one({"_id": directory_id})
    if deleted is not None:
        await collection.update_one({"_id": directory_id}, {"$set": {"deleted_at": None, "updated_at": now}})
        return directory_id
    try:
        await collection.insert_one({
            "_id": directory_id, "main_id": tenant_id, "owner_user_id": owner,
            "parent_id": "", "name": "对话产物", "system_key": CONVERSATION_ARTIFACT_DIRECTORY_KEY,
            "created_at": now, "updated_at": now, "deleted_at": None,
        })
    except Exception:
        # A concurrent turn may have inserted the same deterministic directory.
        existing = await collection.find_one({"_id": directory_id})
        if existing is None:
            raise
        if existing.get("deleted_at") is not None:
            await collection.update_one({"_id": directory_id}, {"$set": {"deleted_at": None, "updated_at": now}})
    return directory_id


async def ingest_turn_artifacts(
    *, binding: dict[str, Any], message_id: str, documents: list[dict[str, Any]] | None,
) -> int:
    archived = 0
    try:
        if not documents:
            return 0
        main_id = str(binding.get("tenant_id") or "")
        user_id = str(binding.get("user_id") or "")
        if not main_id or not user_id:
            return 0
        tenant_id = resolve_main_id(main_id)
        session_id = str(binding.get("conversation_id") or "")
        candidates: list[tuple[str, dict[str, Any]]] = []
        seen: set[str] = set()
        for document in documents:
            if not isinstance(document, dict):
                continue
            path = document.get("object_path")
            if not isinstance(path, str) or not path.strip() or path in seen:
                continue
            if Path(path).suffix.lower() not in SUPPORTED_SUFFIXES:
                continue
            if str(document.get("visibility") or "").lower() == "internal":
                continue
            seen.add(path)
            candidates.append((path, document))
        if not candidates:
            return 0
        archived_rows = await get_db()[RESOURCE_COLLECTION].find({
            "main_id": tenant_id, "owner_user_id": user_id,
            "source_object_path": {"$in": list(seen)}, "deleted_at": None,
        }).to_list(length=len(seen))
        archived_paths = {str(row.get("source_object_path") or "") for row in archived_rows}
        candidates = [(path, document) for path, document in candidates if path not in archived_paths]
        if not candidates:
            return 0
        directory_id = await ensure_conversation_artifact_directory(main_id=tenant_id, owner_user_id=user_id)
        service = PersonalKnowledgeService()
        storage = ObjectStorageClient()
        for path, document in candidates:
            try:
                data = storage.read_bytes(path)
                if not data or len(data) > MAX_ARTIFACT_BYTES:
                    continue
                try:
                    await user_space_service.enforce_user_space_quota(tenant_id, user_id, len(data))
                except user_space_service.UserSpaceFullError:
                    logger.warning("user space full; skipping artifact archive for %s", path)
                    continue
                name = Path(str(document.get("filename") or "")).name or Path(path).name
                if not Path(name).suffix:
                    name = f"{name}{Path(path).suffix}"
                stem = Path(name).stem or name
                description = f"来自会话 {session_id} 的对话产物"
                headers = Headers({"content-type": str(document["content_type"])}) if document.get("content_type") else None
                upload_file = UploadFile(io.BytesIO(data), filename=name, size=len(data), headers=headers)
                resource_id = f"{tenant_id}:conversation:{user_id}:{path}"
                try:
                    resource = await service.create_resource(
                        main_id=tenant_id, owner_user_id=user_id, filename=name,
                        directory_id=directory_id, name=stem, description=description,
                        tags=["对话产物"], source="conversation", source_object_path=path,
                        resource_id=resource_id,
                    )
                except Exception as exc:
                    # A concurrent turn finalization may have archived the same path.
                    if "E11000" not in str(exc) and "duplicate" not in str(exc).lower():
                        raise
                    continue
                resource_id = str(resource["_id"])
                try:
                    uploaded = await knowledge_lifecycle_client.upload(
                        main_id=tenant_id, owner_user_id=user_id, resource_id=resource_id,
                        file=upload_file, name=stem, description=description, tags=["对话产物"],
                    )
                    await service.mark_upload(resource_id=resource_id, document=uploaded)
                    archived += 1
                except Exception as exc:
                    logger.exception("failed to upload conversation artifact %s", path)
                    await service.mark_upload(resource_id=resource_id, error=str(exc))
            except Exception:
                logger.exception("failed to archive conversation artifact %s", path)
    except Exception:
        logger.exception("failed to archive turn artifacts into personal knowledge")
    return archived
