"""Version history, conflict-safe restore, and snapshots for deliverables."""
from __future__ import annotations

import hashlib
import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.principal import ApiPrincipal, require_end_user_principal
from app.core.db import get_db
from app.services.document_access import assert_object_path_access
from app.services.document_version_store import (
    VERSIONS_COLLECTION,
    get_version_by_id,
    record_document_version,
    serialize_version,
)
from app.utils.object_storage import ObjectStorageClient

router = APIRouter(dependencies=[Depends(require_end_user_principal)])


class RecordVersionRequest(BaseModel):
    object_path: str = Field(min_length=1, max_length=1024)
    content: str = Field(default="", max_length=5_000_000)
    content_type: str = Field(default="text/markdown", max_length=120)
    label: str = Field(default="", max_length=200)
    source: str = Field(default="manual", max_length=40)


class RestoreVersionRequest(BaseModel):
    target_object_path: Optional[str] = Field(default=None, max_length=1024)
    base_sha256: Optional[str] = Field(default=None, max_length=128)


async def _owned_version_or_404(db: Any, principal: ApiPrincipal, version_id: str) -> dict[str, Any]:
    doc = await get_version_by_id(db, version_id)
    if not doc or str(doc.get("main_id") or "") != str(principal.main_id or ""):
        raise HTTPException(status_code=404, detail="version_not_found")
    if str(doc.get("user_id") or "") != str(principal.user_id or ""):
        raise HTTPException(status_code=404, detail="version_not_found")
    return doc


@router.get("/documents/versions")
async def list_document_versions(
    object_path: str = Query(min_length=1, max_length=1024),
    principal: ApiPrincipal = Depends(require_end_user_principal),
) -> dict[str, Any]:
    db = get_db()
    path = await assert_object_path_access(db, principal=principal, object_path=object_path)
    rows = await db[VERSIONS_COLLECTION].find({
        "main_id": str(principal.main_id or ""),
        "object_path": path,
    }).sort("version", -1).limit(50).to_list(length=50)
    return {"code": 0, "data": {"items": [serialize_version(r) for r in rows]}}


@router.post("/documents/versions/record")
async def record_version(
    payload: RecordVersionRequest,
    principal: ApiPrincipal = Depends(require_end_user_principal),
) -> dict[str, Any]:
    db = get_db()
    path = await assert_object_path_access(db, principal=principal, object_path=payload.object_path, write=True)
    try:
        item = await record_document_version(
            db,
            main_id=str(principal.main_id or ""),
            user_id=str(principal.user_id or ""),
            object_path=path,
            content=payload.content,
            content_type=payload.content_type,
            label=payload.label or "手动快照",
            source=payload.source or "manual",
        )
    except ValueError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    return {"code": 0, "data": item}


@router.get("/documents/versions/{version_id}")
async def get_document_version(
    version_id: str,
    principal: ApiPrincipal = Depends(require_end_user_principal),
) -> dict[str, Any]:
    doc = await _owned_version_or_404(get_db(), principal, version_id)
    return {"code": 0, "data": serialize_version(doc, include_content=True)}


@router.post("/documents/versions/{version_id}/restore")
async def restore_document_version(
    version_id: str,
    payload: Optional[RestoreVersionRequest] = None,
    principal: ApiPrincipal = Depends(require_end_user_principal),
) -> dict[str, Any]:
    db = get_db()
    doc = await _owned_version_or_404(db, principal, version_id)
    original_path = str(doc.get("object_path") or "")
    target = str((payload.target_object_path if payload else None) or "").strip()

    uploader = ObjectStorageClient()
    content_text = str(doc.get("content") or "")
    content_bytes = content_text.encode("utf-8")

    if target and target != original_path:
        # Writing to a brand-new copy path inside the caller's namespace.
        from app.enterprise_capabilities.artifacts.references import safe_owner_prefix
        clean_target = target.lstrip("/")
        if not clean_target.startswith(safe_owner_prefix(str(principal.user_id))) or ".." in clean_target.split("/"):
            raise HTTPException(status_code=403, detail="artifact_access_denied")
        target_path = clean_target
    elif target == original_path and original_path:
        target_path = await assert_object_path_access(db, principal=principal, object_path=original_path, write=True)
        try:
            current_bytes = uploader.read_bytes(target_path)
        except Exception:
            current_bytes = b""
        if payload and payload.base_sha256:
            if hashlib.sha256(current_bytes).hexdigest() != payload.base_sha256:
                raise HTTPException(status_code=409, detail="version_conflict")
        if current_bytes:
            await record_document_version(
                db, main_id=str(principal.main_id or ""), user_id=str(principal.user_id or ""),
                object_path=target_path, content=current_bytes.decode("utf-8", errors="ignore"),
                content_type=str(doc.get("content_type") or "text/plain"),
                label="回滚前自动备份", source="auto-save-before-restore",
            )
    else:
        stem, dot, ext = original_path.rpartition(".")
        suffix = f"{dot}{ext}" if dot else ".txt"
        base = stem if dot else original_path
        target_path = f"{base}_restored_v{doc.get('version')}_{uuid.uuid4().hex[:6]}{suffix}"
        await assert_object_path_access(db, principal=principal, object_path=target_path, write=True)

    content_type = str(doc.get("content_type") or "text/plain")
    uploader.write_bytes(target_path, content_bytes, content_type=content_type)
    item = await record_document_version(
        db, main_id=str(principal.main_id or ""), user_id=str(principal.user_id or ""),
        object_path=target_path, content=content_text, content_type=content_type,
        label=f"从版本 {doc.get('version')} 恢复", source="restore",
    )
    return {"code": 0, "data": {
        "object_path": target_path,
        "sha256": hashlib.sha256(content_bytes).hexdigest(),
        "url": uploader.sign_url(target_path),
        "version": item["version"],
    }}
