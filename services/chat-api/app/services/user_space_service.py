"""Unified user-space quota accounting and file management."""

from __future__ import annotations

import datetime
import logging
import os
import shutil
from pathlib import Path, PurePosixPath
from typing import Any

from bson import ObjectId

from app.core.db import get_db
from app.core.tenant import resolve_main_id
from app.execution_isolation.personal_space import (
    conversation_space_key,
    personal_space_root,
    user_space_limit_bytes,
)
from app.utils.oss_uploader import ObjectStorageClient

logger = logging.getLogger(__name__)

ARTIFACT_DIRECTORY_KEY = "conversation-artifacts"
TARGET_RATIOS = {
    "artifacts": 0.35,
    "uploads": 0.20,
    "knowledge": 0.20,
    "execution": 0.25,
}
UPLOAD_KINDS = {"image", "document"}


class UserSpaceFullError(Exception):
    def __init__(self, used_bytes: int, limit_bytes: int) -> None:
        super().__init__("user_space_full")
        self.used_bytes = used_bytes
        self.limit_bytes = limit_bytes


def _iso(value: Any) -> str:
    if isinstance(value, datetime.datetime):
        return value.isoformat()
    return str(value or "")


def _owner_segment(user_id: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in str(user_id or "").strip())
    return safe or "anonymous"


def _artifact_directory_id(main_id: str, user_id: str) -> str:
    return f"{resolve_main_id(main_id)}:{ARTIFACT_DIRECTORY_KEY}:{user_id}"


async def _session_lookup(db: Any, main_id: str, user_id: str) -> tuple[dict[str, str], dict[str, tuple[str, str]]]:
    by_id: dict[str, str] = {}
    owned = await db.chat_sessions.find(
        {"main_id": main_id, "user_id": user_id}, {"_id": 1, "title": 1},
    ).to_list(length=5000)
    for row in owned:
        by_id[str(row.get("_id") or "")] = str(row.get("title") or "")
    participants = await db.session_participants.find(
        {"main_id": main_id, "user_id": user_id, "removed_at": None}, {"conversation_id": 1},
    ).to_list(length=5000)
    missing: list[ObjectId] = []
    for row in participants:
        cid = str(row.get("conversation_id") or "")
        if cid and cid not in by_id and ObjectId.is_valid(cid):
            missing.append(ObjectId(cid))
    if missing:
        rows = await db.chat_sessions.find(
            {"main_id": main_id, "_id": {"$in": missing}}, {"_id": 1, "title": 1},
        ).to_list(length=len(missing))
        for row in rows:
            by_id[str(row.get("_id") or "")] = str(row.get("title") or "")
    by_hash = {conversation_space_key(cid): (cid, title) for cid, title in by_id.items() if cid}
    return by_id, by_hash


def _stored_size(storage: ObjectStorageClient, object_path: str, stored: Any) -> int:
    try:
        size = int(stored or 0)
    except (TypeError, ValueError):
        size = 0
    if size > 0:
        return size
    if storage.storage_backend == "local":
        try:
            return int(storage.local_file_path(object_path).stat().st_size)
        except (OSError, ValueError):
            return 0
    return 0


async def _collect_uploads(
    db: Any, main_id: str, user_id: str, *, include_urls: bool = False,
) -> tuple[list[dict[str, Any]], int]:
    storage = ObjectStorageClient()
    prefix = _owner_segment(user_id) + "/"
    session_titles, _ = await _session_lookup(db, main_id, user_id)
    metadata_rows = await db.chat_uploads.find(
        {"main_id": main_id, "user_id": user_id},
    ).to_list(length=5000)
    metadata = {str(row.get("_id") or ""): row for row in metadata_rows if row.get("_id")}
    items: dict[str, dict[str, Any]] = {}
    cursor = db.chat_messages.find(
        {
            "main_id": main_id,
            "user_id": user_id,
            "role": "user",
            "$or": [{"documents.0": {"$exists": True}}, {"images.0": {"$exists": True}}],
        },
        {"session_id": 1, "documents": 1, "images": 1, "created_at": 1, "message_id": 1},
    ).sort("created_at", -1)
    async for message in cursor:
        session_id = str(message.get("session_id") or "")
        for image in list(message.get("images") or []):
            _admit_upload(items, image, "image", session_id, session_titles, metadata, storage, prefix, message.get("created_at"))
        for document in list(message.get("documents") or []):
            _admit_upload(items, document, "document", session_id, session_titles, metadata, storage, prefix, message.get("created_at"))
    for path, meta in metadata.items():
        if path in items:
            continue
        kind = str(meta.get("kind") or "document")
        if kind not in UPLOAD_KINDS:
            kind = "document"
        filename = str(meta.get("filename") or Path(path).name)
        items[path] = {
            "id": path,
            "objectPath": path,
            "name": filename,
            "size": _stored_size(storage, path, meta.get("size")),
            "contentType": str(meta.get("content_type") or ""),
            "kind": kind,
            "conversationId": "",
            "conversationTitle": "",
            "createdAt": _iso(meta.get("created_at")),
            "uploaded": False,
        }
    ordered = sorted(items.values(), key=lambda item: (item.get("createdAt") or "", item.get("name") or ""), reverse=True)
    if include_urls:
        for item in ordered:
            try:
                item["url"] = storage.sign_url(item["objectPath"]) or ""
            except Exception:
                item["url"] = ""
            item.pop("uploaded", None)
    total_bytes = sum(int(item.get("size") or 0) for item in ordered)
    return ordered, total_bytes


def _admit_upload(
    items: dict[str, dict[str, Any]], raw: Any, kind: str, session_id: str,
    session_titles: dict[str, str], metadata: dict[str, dict[str, Any]],
    storage: ObjectStorageClient, prefix: str, created_at: Any,
) -> None:
    if not isinstance(raw, dict):
        return
    path = str(raw.get("object_path") or "").strip()
    if not path or path in items:
        return
    meta = metadata.get(path) or {}
    if not (path.startswith(prefix) or meta):
        return
    filename = str(raw.get("filename") or raw.get("name") or meta.get("filename") or Path(path).name)
    content_type = str(raw.get("content_type") or meta.get("content_type") or "")
    actual_kind = "image" if kind == "image" else str(meta.get("kind") or "document")
    if actual_kind not in UPLOAD_KINDS:
        actual_kind = "document"
    items[path] = {
        "id": path,
        "objectPath": path,
        "name": filename,
        "size": _stored_size(storage, path, raw.get("size") or meta.get("size")),
        "contentType": content_type,
        "kind": actual_kind,
        "conversationId": session_id,
        "conversationTitle": session_titles.get(session_id, ""),
        "createdAt": _iso(created_at or meta.get("created_at")),
        "uploaded": True,
    }


async def _personal_knowledge_usage(db: Any, main_id: str, user_id: str) -> dict[str, Any]:
    artifact_dir = _artifact_directory_id(main_id, user_id)
    resources = await db.knowledge_resources.find(
        {"main_id": main_id, "owner_user_id": user_id, "deleted_at": None},
    ).to_list(length=10000)
    document_ids: list[str] = []
    for row in resources:
        for key in ("active_document_id", "processing_document_id"):
            value = str(row.get(key) or "")
            if value:
                document_ids.append(value)
    sizes: dict[str, int] = {}
    if document_ids:
        docs = await db.knowledge_documents.find(
            {"_id": {"$in": list(dict.fromkeys(document_ids))}}, {"_id": 1, "file_size": 1},
        ).to_list(length=len(document_ids))
        sizes = {str(row.get("_id") or ""): int(row.get("file_size") or 0) for row in docs}
    artifacts: list[int] = []
    knowledge: list[int] = []
    for row in resources:
        is_artifact = str(row.get("source") or "") == "conversation" or str(row.get("directory_id") or "") == artifact_dir
        doc_id = str(row.get("active_document_id") or row.get("processing_document_id") or "")
        size = sizes.get(doc_id, 0)
        if is_artifact:
            artifacts.append(size)
        else:
            knowledge.append(size)
    return {
        "artifacts": {"bytes": sum(artifacts), "count": len(artifacts)},
        "knowledge": {"bytes": sum(knowledge), "count": len(knowledge)},
    }


def _walk_personal_files(root: Path):
    if not root.is_dir():
        return
    stack = [root]
    while stack:
        current = stack.pop()
        try:
            entries = list(os.scandir(current))
        except OSError:
            continue
        for entry in entries:
            try:
                if entry.is_symlink():
                    continue
                if entry.is_dir(follow_symlinks=False):
                    stack.append(Path(entry.path))
                elif entry.is_file(follow_symlinks=False):
                    stat = entry.stat(follow_symlinks=False)
                    yield Path(entry.path), stat.st_size, stat.st_mtime
            except OSError:
                continue


def _execution_summary(main_id: str, user_id: str) -> dict[str, Any]:
    root = personal_space_root(main_id, user_id)
    bytes_total = 0
    files = 0
    for _path, size, _mtime in _walk_personal_files(root):
        bytes_total += size
        files += 1
    return {"bytes": bytes_total, "count": files}


async def build_overview(main_id: str, user_id: str) -> dict[str, Any]:
    tenant_id = resolve_main_id(main_id)
    db = get_db()
    uploads_items, uploads_bytes = await _collect_uploads(db, tenant_id, user_id)
    uploads_count = len(uploads_items)
    knowledge = await _personal_knowledge_usage(db, tenant_id, user_id)
    execution = _execution_summary(tenant_id, user_id)
    limit = user_space_limit_bytes()
    raw = {
        "artifacts": knowledge["artifacts"],
        "uploads": {"bytes": uploads_bytes, "count": uploads_count},
        "knowledge": knowledge["knowledge"],
        "execution": execution,
    }
    used = sum(int(row["bytes"]) for row in raw.values())
    categories = []
    for key in ("artifacts", "uploads", "knowledge", "execution"):
        row = raw[key]
        bytes_used = int(row["bytes"])
        target_ratio = TARGET_RATIOS[key]
        categories.append({
            "key": key,
            "bytes": bytes_used,
            "count": int(row["count"]),
            "targetRatio": target_ratio,
            "targetBytes": int(limit * target_ratio),
            "percentOfUsed": (bytes_used / used) if used else 0.0,
            "percentOfLimit": (bytes_used / limit) if limit else 0.0,
            "overTarget": bytes_used > limit * target_ratio,
        })
    return {
        "limitBytes": limit,
        "usedBytes": used,
        "remainingBytes": max(0, limit - used),
        "percentUsed": (used / limit) if limit else 0.0,
        "overQuota": used > limit,
        "categories": categories,
        "updatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }


async def enforce_user_space_quota(main_id: str, user_id: str, additional_bytes: int) -> None:
    if additional_bytes <= 0:
        return
    overview = await build_overview(main_id, user_id)
    if overview["usedBytes"] + int(additional_bytes) > overview["limitBytes"]:
        raise UserSpaceFullError(overview["usedBytes"], overview["limitBytes"])


async def list_chat_uploads(main_id: str, user_id: str) -> dict[str, Any]:
    tenant_id = resolve_main_id(main_id)
    items, total = await _collect_uploads(get_db(), tenant_id, user_id, include_urls=True)
    return {"items": items, "totalBytes": total}


async def _remove_object_references(db: Any, main_id: str, object_path: str) -> None:
    if not object_path:
        return
    await db.chat_messages.update_many(
        {
            "main_id": main_id,
            "$or": [
                {"documents": {"$elemMatch": {"object_path": object_path}}},
                {"images": {"$elemMatch": {"object_path": object_path}}},
            ],
        },
        {"$pull": {"documents": {"object_path": object_path}, "images": {"object_path": object_path}}},
    )


async def delete_chat_uploads(main_id: str, user_id: str, object_paths: list[str]) -> dict[str, Any]:
    tenant_id = resolve_main_id(main_id)
    db = get_db()
    items, _total = await _collect_uploads(db, tenant_id, user_id, include_urls=False)
    by_path = {str(item["objectPath"]): item for item in items}
    storage = ObjectStorageClient()
    deleted = 0
    freed = 0
    for path in list(dict.fromkeys(str(value or "").strip() for value in object_paths)):
        if not path:
            continue
        item = by_path.get(path)
        if item is None:
            continue
        await _remove_object_references(db, tenant_id, path)
        await db.chat_uploads.delete_one({"_id": path, "main_id": tenant_id, "user_id": user_id})
        try:
            storage.delete_object(path)
        except Exception:
            logger.exception("failed to delete uploaded object %s", path)
        deleted += 1
        freed += int(item.get("size") or 0)
    return {"deleted": deleted, "freedBytes": freed}


async def cleanup_artifact_source(main_id: str, user_id: str, resource: dict[str, Any]) -> None:
    tenant_id = resolve_main_id(main_id)
    path = str(resource.get("source_object_path") or "").strip()
    if not path:
        return
    db = get_db()
    try:
        await _remove_object_references(db, tenant_id, path)
    except Exception:
        logger.exception("failed to remove artifact references for %s", path)
    try:
        ObjectStorageClient().delete_object(path)
    except Exception:
        logger.exception("failed to delete artifact object %s", path)


async def list_execution_files(main_id: str, user_id: str) -> dict[str, Any]:
    tenant_id = resolve_main_id(main_id)
    db = get_db()
    _by_id, by_hash = await _session_lookup(db, tenant_id, user_id)
    root = personal_space_root(tenant_id, user_id)
    items: list[dict[str, Any]] = []
    total_bytes = 0
    total_files = 0
    for path, size, mtime in _walk_personal_files(root):
        total_bytes += size
        total_files += 1
        if len(items) >= 2000:
            continue
        try:
            relative = path.relative_to(root)
        except ValueError:
            continue
        parts = relative.parts
        kind = "workspace"
        conversation_id = ""
        conversation_title = ""
        if len(parts) >= 3 and parts[0] == "conversations":
            conversation_hash = parts[1]
            conversation_id, conversation_title = by_hash.get(conversation_hash, ("", ""))
            if len(parts) >= 4 and parts[2] == "inputs":
                kind = "input"
            elif len(parts) >= 4 and parts[2] == "outputs":
                kind = "output"
            else:
                kind = "workspace"
        items.append({
            "path": relative.as_posix(),
            "name": path.name,
            "size": size,
            "modifiedAt": datetime.datetime.fromtimestamp(mtime, tz=datetime.timezone.utc).isoformat(),
            "kind": kind,
            "conversationId": conversation_id,
            "conversationTitle": conversation_title,
        })
    items.sort(key=lambda item: (item.get("size") or 0, item.get("modifiedAt") or ""), reverse=True)
    return {"items": items, "totalBytes": total_bytes, "totalFiles": total_files, "truncated": total_files > len(items)}


def _resolve_execution_path(root: Path, relative: str) -> Path:
    token = PurePosixPath(str(relative or "").replace("\\", "/"))
    if token.is_absolute() or not token.parts or any(part in ("", ".", "..") for part in token.parts):
        raise ValueError("Invalid execution path")
    candidate = root / Path(*token.parts)
    if candidate.is_symlink():
        raise ValueError("Invalid execution path")
    resolved = candidate.resolve()
    root_resolved = root.resolve()
    if resolved == root_resolved or not resolved.is_relative_to(root_resolved):
        raise ValueError("Invalid execution path")
    return candidate


def _prune_empty_dirs(directory: Path, root: Path) -> None:
    current = directory
    while current != root:
        try:
            current.rmdir()
        except OSError:
            break
        current = current.parent


def delete_execution_paths(main_id: str, user_id: str, paths: list[str]) -> dict[str, Any]:
    root = personal_space_root(resolve_main_id(main_id), user_id)
    if not root.is_dir():
        return {"deleted": 0, "freedBytes": 0}
    deleted = 0
    freed = 0
    for relative in list(dict.fromkeys(str(value or "").strip() for value in paths)):
        if not relative:
            continue
        try:
            target = _resolve_execution_path(root, relative)
        except ValueError:
            continue
        if not target.is_file():
            continue
        try:
            size = target.stat().st_size
            target.unlink()
        except OSError:
            continue
        deleted += 1
        freed += size
        _prune_empty_dirs(target.parent, root)
    return {"deleted": deleted, "freedBytes": freed}


def _remove_tree_entry(entry: Path, root: Path) -> int:
    if entry.is_symlink():
        entry.unlink(missing_ok=True)
        return 0
    resolved = entry.resolve()
    if not resolved.is_relative_to(root.resolve()) or resolved == root.resolve():
        return 0
    freed = 0
    if entry.is_dir():
        for path, size, _mtime in _walk_personal_files(entry):
            freed += size
        shutil.rmtree(entry, ignore_errors=True)
    elif entry.is_file():
        try:
            freed = entry.stat().st_size
            entry.unlink()
        except OSError:
            freed = 0
    return freed


def clear_execution_space(main_id: str, user_id: str, scope: str = "all", conversation_id: str = "") -> dict[str, Any]:
    root = personal_space_root(resolve_main_id(main_id), user_id)
    if not root.is_dir():
        return {"deleted": 0, "freedBytes": 0}
    freed = 0
    if scope == "conversation":
        if not conversation_id:
            raise ValueError("conversation_id is required")
        target = root / "conversations" / conversation_space_key(conversation_id)
        if target.exists() and not target.is_symlink() and target.resolve().is_relative_to(root.resolve()):
            freed += _remove_tree_entry(target, root)
        return {"deleted": 1 if freed else 0, "freedBytes": freed}
    try:
        entries = list(os.scandir(root))
    except OSError:
        return {"deleted": 0, "freedBytes": 0}
    for entry in entries:
        if scope == "workspace" and entry.name == "conversations":
            continue
        try:
            freed += _remove_tree_entry(Path(entry.path), root)
        except OSError:
            continue
    return {"deleted": 1, "freedBytes": freed}


def remove_conversation_space(main_id: str, user_id: str, conversation_id: str) -> int:
    try:
        result = clear_execution_space(main_id, user_id, "conversation", conversation_id)
        return int(result.get("freedBytes") or 0)
    except Exception:
        logger.exception("failed to clean personal space for conversation %s", conversation_id)
        return 0
