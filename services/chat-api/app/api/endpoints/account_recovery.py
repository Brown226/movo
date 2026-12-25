"""Public self-registration and security-question password recovery endpoints."""
import asyncio

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from app.core.end_user_auth import hash_password
from app.core.db import get_db
from app.product.extensions import configured_registration_mode, is_self_registration_enabled
from app.services.rate_limit import enforce_rate_limit
from app.services.account_recovery import (
    fetch_recovery_questions,
    find_reset_target_user,
    get_security_questions_status,
    reset_password_with_security_answers,
    update_security_questions_for_user,
)
from app.services.end_user_session import resolve_session_user
from app.services.self_registration import _resolve_tenant, list_public_departments, register_end_user

router = APIRouter()


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def _require_self_registration_enabled() -> None:
    if not is_self_registration_enabled() or await configured_registration_mode() == "invite":
        raise HTTPException(status_code=403, detail="self_registration_disabled")


class SecurityQuestionPair(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=2, max_length=64)
    answer: str = Field(min_length=2, max_length=64)


class SelfRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=64)
    loginName: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=10, max_length=128)
    email: str = Field(default="", max_length=128)
    mobile: str = Field(default="", max_length=32)
    departmentId: str = Field(default="", max_length=64)
    securityQuestions: list[SecurityQuestionPair] = Field(min_length=2, max_length=2)


class ForgotPasswordQuestionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=64)


class ForgotPasswordResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    loginName: str = Field(min_length=1, max_length=64)
    mainId: str = Field(default="", max_length=64)
    answers: list[str] = Field(min_length=2, max_length=2)
    newPassword: str = Field(min_length=10, max_length=128)


class SecurityQuestionsUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    currentPassword: str = Field(default="", max_length=128)
    securityQuestions: list[SecurityQuestionPair] = Field(min_length=2, max_length=2)


@router.post("/auth/register")
async def self_register(payload: SelfRegisterRequest, request: Request) -> dict:
    await _require_self_registration_enabled()
    await enforce_rate_limit("register_ip", _client_ip(request), limit=10, window_seconds=3600)
    data = await register_end_user(
        get_db(),
        name=payload.name,
        login_name=payload.loginName,
        password=payload.password,
        security_questions=[item.model_dump() for item in payload.securityQuestions],
        email=payload.email,
        mobile=payload.mobile,
        department_id=payload.departmentId,
    )
    return {"code": 0, "data": data}


@router.get("/auth/register/departments")
async def registration_departments() -> dict:
    await _require_self_registration_enabled()
    departments = await list_public_departments(get_db())
    return {"code": 0, "data": {"departments": departments}}


@router.post("/auth/password/forgot/questions")
async def forgot_password_questions(payload: ForgotPasswordQuestionsRequest, request: Request) -> dict:
    ip = _client_ip(request)
    await enforce_rate_limit("forgot_q_ip", ip, limit=10, window_seconds=60)
    await enforce_rate_limit("forgot_q_user", payload.username.strip().lower(), limit=5, window_seconds=60)
    data = await fetch_recovery_questions(get_db(), payload.username)
    return {"code": 0, "data": data}


@router.post("/auth/password/forgot/reset")
async def forgot_password_reset(payload: ForgotPasswordResetRequest, request: Request) -> dict:
    ip = _client_ip(request)
    await enforce_rate_limit("forgot_r_ip", ip, limit=10, window_seconds=60)
    await enforce_rate_limit("forgot_r_user", payload.loginName.strip().lower(), limit=5, window_seconds=60)
    db = get_db()
    target_main = payload.mainId.strip()
    if not target_main:
        try:
            target_main, _org = await _resolve_tenant(db)
        except HTTPException:
            target_main = ""
    user = await find_reset_target_user(db, payload.loginName, target_main)
    if user is None or not user.get("security_questions"):
        await asyncio.to_thread(hash_password, payload.newPassword)
        if user is not None:
            await reset_password_with_security_answers(db, user, payload.answers, payload.newPassword)
        raise HTTPException(status_code=400, detail="invalid_recovery_credentials")
    await reset_password_with_security_answers(
        db,
        user,
        payload.answers,
        payload.newPassword,
    )
    return {"code": 0, "data": {"loginName": user.get("login_name") or payload.loginName}}


@router.get("/auth/security-questions")
async def get_my_security_questions(authorization: str | None = Header(default=None)) -> dict:
    resolved = await resolve_session_user(authorization)
    data = await get_security_questions_status(resolved["user"])
    return {"code": 0, "data": data}


@router.put("/auth/security-questions")
async def update_my_security_questions(
    payload: SecurityQuestionsUpdateRequest,
    authorization: str | None = Header(default=None),
) -> dict:
    resolved = await resolve_session_user(authorization)
    await update_security_questions_for_user(
        get_db(),
        resolved["user"],
        payload.currentPassword,
        [item.model_dump() for item in payload.securityQuestions],
    )
    return {"code": 0, "data": {"configured": True}}
