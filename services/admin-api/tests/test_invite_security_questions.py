import pytest
from fastapi import HTTPException

from app.api.error_locale import localize_detail
from app.core.security import verify_password
from app.services.invite_security_questions import SecurityQuestionItem, build_security_question_updates


def test_none_items_keep_legacy_behavior() -> None:
    assert build_security_question_updates(None) == {}


def test_builds_hashed_answers_and_normalizes_case() -> None:
    items = [
        SecurityQuestionItem(question="First school?", answer="  Hope Primary "),
        SecurityQuestionItem(question="Birth city?", answer="Shijiazhuang"),
    ]
    updates = build_security_question_updates(items)
    docs = updates["security_questions"]
    assert len(docs) == 2
    assert "Hope Primary" not in str(docs) and "Shijiazhuang" not in str(docs)
    assert verify_password("hope primary", docs[0]["answer_hash"], docs[0]["answer_salt"])
    assert verify_password("shijiazhuang", docs[1]["answer_hash"], docs[1]["answer_salt"])


@pytest.mark.parametrize(
    "items",
    [
        [SecurityQuestionItem(question="Q1?", answer="aa")],
        [
            SecurityQuestionItem(question="Same?", answer="aa"),
            SecurityQuestionItem(question=" same? ", answer="bb"),
        ],
        [
            SecurityQuestionItem(question="Q1?", answer="a "),
            SecurityQuestionItem(question="Q2?", answer="bb"),
        ],
    ],
)
def test_rejects_invalid_items(items) -> None:
    with pytest.raises(HTTPException) as err:
        build_security_question_updates(items)
    assert err.value.status_code == 400
    assert localize_detail(err.value.detail, 400, "en-US") != err.value.detail
