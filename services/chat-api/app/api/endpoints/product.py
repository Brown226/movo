from fastapi import APIRouter

from app.core.db import get_db
from app.product.extensions import (
    configured_registration_mode,
    get_product_extension,
    is_self_registration_allowed,
)
from app.services.password_email_recovery import is_email_recovery_enabled


router = APIRouter(tags=["product"])


@router.get("/product/capabilities")
async def product_capabilities() -> dict[str, object]:
    try:
        mode = await configured_registration_mode()
        allowed = await is_self_registration_allowed()
    except Exception:
        mode = "invite"
        allowed = False
    try:
        email_recovery = await is_email_recovery_enabled(get_db())
    except Exception:
        email_recovery = False
    payload = get_product_extension().capability_payload()
    return {
        **payload,
        "features": {**payload.get("features", {}), "selfRegistration": allowed},
        "registrationMode": mode,
        "emailRecoveryEnabled": email_recovery,
    }
