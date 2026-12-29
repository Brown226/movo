"""Public email-code password recovery endpoints (rate limited)."""

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from app.core.db import get_db
from app.services.password_email_recovery import (
    reset_password_by_email_code,
    send_email_reset_code,
)
from app.services.rate_limit import enforce_rate_limit

router = APIRouter()


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


class EmailCodeSendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    identity: str = Field(min_length=1, max_length=64)
    mainId: str = Field(default="", max_length=64)


class EmailCodeResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    identity: str = Field(min_length=1, max_length=64)
    code: str = Field(min_length=4, max_length=12)
    newPassword: str = Field(min_length=10, max_length=128)
    mainId: str = Field(default="", max_length=64)


@router.post("/auth/password/forgot/email/send")
async def forgot_password_email_send(payload: EmailCodeSendRequest, request: Request) -> dict:
    ip = _client_ip(request)
    key = payload.identity.strip().lower()
    await enforce_rate_limit("forgot_email_send_ip", ip, limit=8, window_seconds=60)
    await enforce_rate_limit("forgot_email_send_user", key, limit=5, window_seconds=60)
    data = await send_email_reset_code(get_db(), payload.identity, main_id=payload.mainId.strip())
    return {"code": 0, "data": data}


@router.post("/auth/password/forgot/email/reset")
async def forgot_password_email_reset(payload: EmailCodeResetRequest, request: Request) -> dict:
    ip = _client_ip(request)
    key = payload.identity.strip().lower()
    await enforce_rate_limit("forgot_email_reset_ip", ip, limit=10, window_seconds=60)
    await enforce_rate_limit("forgot_email_reset_user", key, limit=6, window_seconds=60)
    data = await reset_password_by_email_code(
        get_db(),
        payload.identity,
        payload.code,
        payload.newPassword,
        main_id=payload.mainId.strip(),
    )
    return {"code": 0, "data": data}


__all__ = ["router"]