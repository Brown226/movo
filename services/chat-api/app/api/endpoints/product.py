from fastapi import APIRouter

from app.product.extensions import configured_registration_mode, get_product_extension


router = APIRouter(tags=["product"])


@router.get("/product/capabilities")
async def product_capabilities() -> dict[str, object]:
    return {
        **get_product_extension().capability_payload(),
        "registrationMode": await configured_registration_mode(),
    }
