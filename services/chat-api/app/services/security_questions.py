"""Security question validation, hashing, and verification helpers."""
from __future__ import annotations

import asyncio
import re
from typing import Any, Iterable

from app.core.end_user_auth import hash_password, verify_password

SECURITY_QUESTION_COUNT = 2
MIN_QUESTION_LENGTH = 2
MAX_QUESTION_LENGTH = 64
MIN_ANSWER_LENGTH = 2
MAX_ANSWER_LENGTH = 64


def normalize_security_answer(value: Any) -> str:
    """Normalize answers so case and extra whitespace do not cause false mismatches."""
    return re.sub(r"\s+", " ", str(value or "").strip()).lower()


def validate_security_pairs(pairs: Iterable[dict[str, str]]) -> list[tuple[str, str]]:
    """Validate and normalize question/answer pairs, raising ValueError with error codes."""
    items = list(pairs or [])
    if len(items) != SECURITY_QUESTION_COUNT:
        raise ValueError("security_questions_count")
    normalized: list[tuple[str, str]] = []
    seen_questions: set[str] = set()
    for item in items:
        question = re.sub(r"\s+", " ", str((item or {}).get("question") or "").strip())
        answer = normalize_security_answer((item or {}).get("answer"))
        if not MIN_QUESTION_LENGTH <= len(question) <= MAX_QUESTION_LENGTH:
            raise ValueError("security_question_invalid")
        if not MIN_ANSWER_LENGTH <= len(answer) <= MAX_ANSWER_LENGTH:
            raise ValueError("security_answer_invalid")
        if question.lower() in seen_questions:
            raise ValueError("security_question_duplicate")
        seen_questions.add(question.lower())
        normalized.append((question, answer))
    return normalized


def build_security_question_docs(pairs: Iterable[dict[str, str]]) -> list[dict[str, str]]:
    """Build hashed storage documents; plaintext answers are never persisted."""
    docs: list[dict[str, str]] = []
    for question, answer in validate_security_pairs(pairs):
        answer_hash, answer_salt = hash_password(answer)
        docs.append({"question": question, "answer_hash": answer_hash, "answer_salt": answer_salt})
    return docs


async def verify_security_answers(user: dict[str, Any], answers: list[str]) -> bool:
    """Verify whether any submitted non-empty answer matches its question; never reveals which item matched."""
    stored = list(user.get("security_questions") or [])
    if len(stored) != SECURITY_QUESTION_COUNT or not (1 <= len(answers) <= SECURITY_QUESTION_COUNT):
        return False
    candidates = [
        (item, answer)
        for item, answer in zip(stored, answers)
        if normalize_security_answer(answer)
    ]
    if not candidates:
        return False
    checks = await asyncio.gather(
        *(
            asyncio.to_thread(
                verify_password,
                normalize_security_answer(answer),
                str(item.get("answer_hash") or ""),
                str(item.get("answer_salt") or ""),
            )
            for item, answer in candidates
        )
    )
    return any(checks)
