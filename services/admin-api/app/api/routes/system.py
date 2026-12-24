from fastapi import APIRouter

from app.core.config import resolved_brand_name, resolved_root_department_name

router = APIRouter()


@router.get("/branding")
async def branding() -> dict[str, object]:
    return {
        "brandName": resolved_brand_name(),
        "rootDepartmentName": resolved_root_department_name(),
    }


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
