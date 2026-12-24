"""Security question fields for invitation-based registration."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.core.security import hash_password

SECURITY_QUESTION_COUNT = 2


class SecurityQuestionItem(BaseModel):
    question: str = Field(min_length=2, max_length=64)
    answer: str = Field(min_length=2, max_length=64)


def _normalize_answer(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip()).lower()


def build_security_question_updates(items: list[SecurityQuestionItem] | None) -> dict[str, Any]:
    """Build hashed security question fields; absent items keep legacy behavior."""
    if items is None:
        return {}
    if len(items) != SECURITY_QUESTION_COUNT:
        raise HTTPException(status_code=400, detail="请设置 2 个密保问题")
    docs: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in items:
        question = re.sub(r"\s+", " ", item.question.strip())
        answer = _normalize_answer(item.answer)
        if len(question) < 2 or len(question) > 64:
            raise HTTPException(status_code=400, detail="密保问题需为 2–64 个字符")
        if len(answer) < 2 or len(answer) > 64:
            raise HTTPException(status_code=400, detail="密保答案需为 2–64 个字符")
        if question.lower() in seen:
            raise HTTPException(status_code=400, detail="两个密保问题不能相同")
        seen.add(question.lower())
        answer_hash, answer_salt = hash_password(answer)
        docs.append({"question": question, "answer_hash": answer_hash, "answer_salt": answer_salt})
    now = datetime.now(timezone.utc)
    return {"security_questions": docs, "security_questions_updated_at": now}
