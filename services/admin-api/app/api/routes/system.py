from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import get_current_admin_user
from app.core.config import resolved_brand_name, resolved_root_department_name
from app.core.db import get_db
from app.core.registration_mode import read_registration_mode, update_registration_mode

router = APIRouter()


class RegistrationModePayload(BaseModel):
    mode: str


@router.get("/branding")
async def branding() -> dict[str, object]:
    return {
        "brandName": resolved_brand_name(),
        "rootDepartmentName": resolved_root_department_name(),
    }


@router.get("/registration-mode")
async def get_registration_mode(_current_user: dict = Depends(get_current_admin_user)) -> dict[str, object]:
    return {"mode": await read_registration_mode(get_db())}


@router.put("/registration-mode")
async def set_registration_mode(
    payload: RegistrationModePayload,
    _current_user: dict = Depends(get_current_admin_user),
) -> dict[str, object]:
    return {"mode": await update_registration_mode(get_db(), payload.mode)}


@router.get("/public/registration-mode")
async def public_registration_mode() -> dict[str, object]:
    return {"mode": await read_registration_mode(get_db())}


@router.get("/meta")
async def meta() -> dict[str, object]:
    return {
        "product": "MOVO Admin",
        "mode": "shell",
        "modules": [
            "organizations",
            "models",
            "skills",
            "workflows",
            "tools",
            "settings",
            "analytics",
        ],
    }
