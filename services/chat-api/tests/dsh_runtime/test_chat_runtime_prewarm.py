from __future__ import annotations

import asyncio

import pytest

from app.dsh_runtime.chat_service import DshChatService
from app.dsh_runtime.profile.models import RuntimeProfileSnapshot


def _profile(version: str) -> RuntimeProfileSnapshot:
    return RuntimeProfileSnapshot(
        profile_version=version,
        content_hash="a" * 64,
        tenant_id="tenant-a",
        subject_user_id="user-a",
        model_source_tenant_id="tenant-a",
        model_instance_id="model-a",
        provider_id="provider-a",
        provider_type="openai_compatible",
        provider_name="provider",
        model_name="model",
        display_name="Model",
        capabilities=("chat",),
    )


class _Profiles:
    def __init__(self, existing: set[str] | None = None) -> None:
        self.existing = existing or set()
        self.compiled: list[dict] = []
        self.published: list[str] = []
        self.lookups: list[str] = []

    async def compile_model_profile(self, **scope):
        self.compiled.append(scope)
        return _profile("rp-warm")

    async def get(self, profile_version):
        self.lookups.append(profile_version)
        if profile_version not in self.existing:
            raise ValueError("published Runtime Profile does not exist")
        return _profile(profile_version)

    async def publish_snapshot(self, snapshot, **scope):
        assert scope == {"actor_id": "user-a", "activate": False}
        self.published.append(snapshot.profile_version)
        return snapshot


class _Coordinator:
    def __init__(self) -> None:
        self.ensured: list[tuple[str, str]] = []

    async def ensure_runtime(self, *, tenant_id, profile_version):
        self.ensured.append((tenant_id, profile_version))
        return type("Runtime", (), {"runtime_id": "runtime-warm"})()


def _service(profiles, coordinator) -> DshChatService:
    service = DshChatService.__new__(DshChatService)
    service._profiles = profiles
    service._coordinator = coordinator
    return service


def test_prewarm_compiles_publishes_missing_profile_and_ensures_runtime():
    profiles = _Profiles()
    coordinator = _Coordinator()
    runtime_id = asyncio.run(_service(profiles, coordinator).prewarm_runtime(
        tenant_id="tenant-a", user_id="user-a", model_instance_id="model-a",
    ))
    assert runtime_id == "runtime-warm"
    assert profiles.compiled == [{
        "tenant_id": "tenant-a", "user_id": "user-a",
        "model_instance_id": "model-a", "conversation": True,
    }]
    assert profiles.published == ["rp-warm"]
    assert coordinator.ensured == [("tenant-a", "rp-warm")]


def test_prewarm_reuses_existing_profile_without_republishing():
    profiles = _Profiles(existing={"rp-warm"})
    coordinator = _Coordinator()
    runtime_id = asyncio.run(_service(profiles, coordinator).prewarm_runtime(
        tenant_id="tenant-a", user_id="user-a",
    ))
    assert runtime_id == "runtime-warm"
    assert profiles.published == []
    assert coordinator.ensured == [("tenant-a", "rp-warm")]


def test_prewarm_surfaces_compile_failures_without_creating_runtime():
    class _FailingProfiles(_Profiles):
        async def compile_model_profile(self, **scope):
            raise PermissionError("model access denied")

    coordinator = _Coordinator()
    with pytest.raises(PermissionError):
        asyncio.run(_service(_FailingProfiles(), coordinator).prewarm_runtime(
            tenant_id="tenant-a", user_id="user-a", model_instance_id="model-a",
        ))
    assert coordinator.ensured == []