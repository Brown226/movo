from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
import importlib
import os
from typing import Any, Callable, Mapping, Protocol, Sequence

from fastapi import APIRouter


COMMUNITY_FEATURES: dict[str, bool] = {
    "passwordLogin": True,
    "smsLogin": False,
    "emailVerification": False,
    "selfRegistration": False,
    "organizationSelfService": False,
    "billing": False,
    "onlinePayment": False,
    "collaborationConnectors": True,
    "enterpriseIamConnectors": False,
}

DEFAULT_BRAND_NAME = "华数智能平台"
DEFAULT_ROOT_DEPARTMENT_NAME = "企业总部"


def configured_brand_name() -> str:
    from app.core.config import get_settings

    return str(getattr(get_settings(), "BRAND_NAME", "") or "").strip() or DEFAULT_BRAND_NAME


def configured_root_department_name() -> str:
    from app.core.config import get_settings

    return str(getattr(get_settings(), "ROOT_DEPARTMENT_NAME", "") or "").strip() or DEFAULT_ROOT_DEPARTMENT_NAME


@dataclass(frozen=True)
class ProductExtension:
    """A distribution-owned extension loaded only when its package is installed."""

    extension_id: str
    edition: str
    features: Mapping[str, bool]
    organization_defaults: Mapping[str, object] = field(default_factory=dict)
    member_limit_resolver: Callable[[Mapping[str, Any] | None], int | None] | None = None
    routers: Sequence[APIRouter] = field(default_factory=tuple)
    startup: Sequence[Callable[[], Any]] = field(default_factory=tuple)
    shutdown: Sequence[Callable[[], Any]] = field(default_factory=tuple)
    knowledge_access_policy: Any | None = None
    shortcut_scheme_resolver: Any | None = None
    model_access_policy: Any | None = None
    resource_access_policy: Any | None = None
    execution_access_policy: Any | None = None
    operation_policy: Any | None = None
    topic_rule_audience_policy: Any | None = None
    login_access_policy: Any | None = None
    team_space_policy: Any | None = None
    memory_provider: Any | None = None
    agent_presentation_resolver: Callable[[str], Any] | None = None
    sso_providers: Sequence[Any] = field(default_factory=tuple)
    bot_providers: Sequence[Any] = field(default_factory=tuple)

    def capability_payload(self) -> dict[str, object]:
        merged = dict(COMMUNITY_FEATURES)
        merged.update({str(key): bool(value) for key, value in self.features.items()})
        merged["selfRegistration"] = is_self_registration_enabled()
        return {
            "edition": self.edition,
            "extensionId": self.extension_id,
            "features": merged,
            "brandName": configured_brand_name(),
            "rootDepartmentName": configured_root_department_name(),
        }


class ProductExtensionFactory(Protocol):
    def __call__(self) -> ProductExtension: ...


async def configured_registration_mode() -> str:
    from app.core.db import get_db

    row = await get_db()["system_settings"].find_one({"_id": "registration_mode"})
    mode = str((row or {}).get("mode") or "self")
    return mode if mode in {"self", "invite"} else "self"


async def is_self_registration_allowed() -> bool:
    from app.core.config import get_settings

    if get_settings().SELF_REGISTRATION_ENABLED is False:
        return False
    return await configured_registration_mode() == "self"


def is_self_registration_enabled() -> bool:
    from app.core.config import get_settings

    override = get_settings().SELF_REGISTRATION_ENABLED
    if override is not None:
        return bool(override)
    module_name = os.getenv("MOVO_PRODUCT_EXTENSION_MODULE", "").strip()
    if not module_name:
        return bool(COMMUNITY_FEATURES["selfRegistration"])
    ext = get_product_extension()
    merged = {**COMMUNITY_FEATURES, **{str(k): bool(v) for k, v in ext.features.items()}}
    return bool(merged["selfRegistration"])


def community_extension() -> ProductExtension:
    return ProductExtension(
        extension_id="movo.community",
        edition="community",
        features=COMMUNITY_FEATURES,
        organization_defaults={
            "edition": "community",
            "tier": "community",
            "billing_enabled": False,
            "user_limit": None,
            "total_points": None,
            "used_points": 0,
            "is_own_model": True,
        },
    )


def _load_factory(module_name: str) -> ProductExtensionFactory:
    module = importlib.import_module(module_name)
    factory = getattr(module, "create_product_extension", None)
    if not callable(factory):
        raise RuntimeError(
            f"Product extension module {module_name!r} must export create_product_extension()"
        )
    return factory


@lru_cache(maxsize=1)
def get_product_extension() -> ProductExtension:
    module_name = os.getenv("MOVO_PRODUCT_EXTENSION_MODULE", "").strip()
    if not module_name:
        return community_extension()
    extension = _load_factory(module_name)()
    if not isinstance(extension, ProductExtension):
        raise RuntimeError(f"Invalid product extension returned by {module_name!r}")
    if extension.edition.strip().lower() == "community":
        raise RuntimeError("Private product extensions cannot identify as the community edition")
    return extension


def reset_product_extension_cache() -> None:
    get_product_extension.cache_clear()
