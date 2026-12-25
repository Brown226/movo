from fastapi import APIRouter

from app.product.extensions import (
    configured_registration_mode,
    get_product_extension,
    is_self_registration_allowed,
)


router = APIRouter(tags=["product"])


@router.get("/product/capabilities")
async def product_capabilities() -> dict[str, object]:
    try:
        mode = await configured_registration_mode()
        allowed = await is_self_registration_allowed()
    except Exception:
        mode = "invite"
        allowed = False
    payload = get_product_extension().capability_payload()
    return {
        **payload,
        "features": {**payload.get("features", {}), "selfRegistration": allowed},
        "registrationMode": mode,
    }
