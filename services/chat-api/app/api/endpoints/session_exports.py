"""Whole-conversation export as Markdown or Word (.docx)."""
from __future__ import annotations

import datetime
import io
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.api.principal import ApiPrincipal, require_end_user_principal
from app.core.db import get_db
from app.dsh_runtime.session_access import SessionReadAuthorizer, SessionReadDeniedError
from app.services.session_identity_projection import resolve_author_projections

router = APIRouter(dependencies=[Depends(require_end_user_principal)])

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class ExportRequest(BaseModel):
    format: str = "md"


def _message_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text") or ""))
            elif isinstance(block, str):
                parts.append(block)
        return "\n".join(p for p in parts if p)
    return str(content or "")


def build_conversation_markdown(title: str, rows: list[tuple[str, str]]) -> str:
    lines = [f"# {title or '对话记录'}", "", f"> 导出时间：{datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", ""]
    for role_label, text in rows:
        lines.extend([f"## {role_label}", "", text.strip() or "（空消息）", "", "---", ""])
    return "\n".join(lines)


def build_conversation_docx(title: str, rows: list[tuple[str, str]]) -> bytes:
    from docx import Document

    doc = Document()
    doc.add_heading(title or "对话记录", level=0)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    doc.add_paragraph(f"导出时间：{stamp}")
    for role_label, text in rows:
        doc.add_heading(role_label, level=1)
        for para in (text.strip() or "（空消息）").split("\n"):
            doc.add_paragraph(para)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@router.post("/sessions/{session_id}/export")
async def export_session(
    session_id: str,
    payload: ExportRequest | None = None,
    principal: ApiPrincipal = Depends(require_end_user_principal),
) -> StreamingResponse:
    fmt = str((payload.format if payload else "md") or "md").strip().lower()
    if fmt in {"markdown", "txt"}:
        fmt = "md"
    if fmt not in {"md", "docx"}:
        raise HTTPException(status_code=400, detail="unsupported_export_format")

    db = get_db()
    try:
        lease = await SessionReadAuthorizer(db).authorize_read(
            session_id, tenant_id=str(principal.main_id or ""), user_id=str(principal.user_id or ""),
        )
    except SessionReadDeniedError as exc:
        raise HTTPException(status_code=404, detail="session_not_found") from exc

    title = str(lease.session.get("title") or "对话记录")
    cursor = db.chat_messages.find(
        {"session_id": lease.session["_id"], "message_type": {"$ne": "context_summary"}},
        {"role": 1, "content": 1, "created_at": 1, "user_id": 1, "seq": 1},
    ).sort([("seq", 1), ("created_at", 1)]).limit(2000)
    messages = await cursor.to_list(length=2000)

    owner_uid = str(lease.session.get("user_id") or principal.user_id or "")
    user_ids = list({str(m.get("user_id") or owner_uid) for m in messages if m.get("role") == "user"})
    authors = await resolve_author_projections(db, tenant_id=str(principal.main_id or ""), user_ids=user_ids)

    rows: list[tuple[str, str]] = []
    for m in messages:
        role = str(m.get("role") or "")
        if role not in {"user", "assistant"}:
            continue
        text = _message_text(m.get("content"))
        if not text.strip():
            continue
        if role == "assistant":
            label = "助手" if principal.main_id else "Assistant"
        else:
            uid = str(m.get("user_id") or owner_uid)
            info = authors.get(uid) or {}
            label = f"用户（{info.get('name') or info.get('display_name') or ''}）" if info else "用户"
            if uid == str(principal.user_id) and not info:
                label = "用户"
        rows.append((label, text))

    safe_base = f"conversation-{session_id[-8:]}"
    filename = f"{title[:40]}.{fmt}" if title else f"{safe_base}.{fmt}"
    disposition = f"attachment; filename=\"{safe_base}.{fmt}\"; filename*=UTF-8''{quote(filename)}"

    if fmt == "docx":
        data = build_conversation_docx(title, rows)
        return StreamingResponse(iter([data]), media_type=DOCX_MIME, headers={"Content-Disposition": disposition})
    data = build_conversation_markdown(title, rows).encode("utf-8")
    return StreamingResponse(iter([data]), media_type="text/markdown; charset=utf-8", headers={"Content-Disposition": disposition})
