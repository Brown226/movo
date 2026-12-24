"""End-to-end model connectivity probe through the real DSH Runtime Host."""

from __future__ import annotations

import asyncio
import time
from typing import Any
from uuid import uuid4

from bson import ObjectId
from bson.errors import InvalidId

from app.core.config import get_settings
from app.core.db import get_db
from app.dsh_runtime.contracts import (
    ContentBlock,
    CreateRuntimeRequest,
    CreateSessionRequest,
    SendMode,
    SendRequest,
    SessionSpec,
)
from app.dsh_runtime.errors import DshTransportError
from app.dsh_runtime.gateway import DshAgentKernelGateway
from app.dsh_runtime.model_gateway.token import ModelGatewayTokenService
from app.dsh_runtime.profile import ModelProfileCompiler, RuntimeProfileResolver
from app.dsh_runtime.profile.store import MongoRuntimeProfileStore
from app.dsh_runtime.profile.catalog import MongoModelCatalog
from app.dsh_runtime.tool_gateway.token import ToolGatewayTokenService
from app.dsh_runtime.transport import HttpKernelHostTransport
from app.llm.configured_models import get_model_config

DEFAULT_PROMPT = "Reply with one short sentence to confirm the end-to-end model connection."


async def _resolve_instance(model_id: str, main_id: str) -> tuple[str, str, str] | None:
    db = get_db()
    row = None
    try:
        oid = ObjectId(model_id)
        row = await db.admin_model_instances.find_one({"_id": oid})
    except InvalidId:
        row = await db.admin_model_instances.find_one({"model_name": model_id})
    if not row:
        return None
    raw_main = str(main_id or "").strip()
    if raw_main == "default":
        raw_main = ""
    tenant_id = str(raw_main or row.get("main_id") or "").strip()
    instance_id = str(row["_id"])
    tenant_id = str(raw_main or row.get("main_id") or tenant_id).strip()
    if not tenant_id:
        return None
    return instance_id, tenant_id, str(row.get("model_name") or "")


def _stage_for_failure(code: str, message: str) -> str:
    blob = f"{code} {message}".upper()
    if "CALLBACK_UNREACHABLE" in blob or ("8000" in blob and "ECONNREFUSED" in blob):
        return "model_gateway_callback"
    if "DSH_RUNTIME" in blob or "HOST_UNAVAILABLE" in blob or "RUNTIME_HOST" in blob:
        return "dsh_runtime"
    return "model_provider"


def build_result(
    *, ok: bool, stage: str, message: str = "", reply: str = "", latency_ms: int = 0,
    model_instance_id: str = "", model_name: str = "", error_code: str = "",
) -> dict[str, Any]:
    return {
        "ok": ok,
        "stage": stage,
        "message": message,
        "reply_preview": reply[:200],
        "latency_ms": int(latency_ms),
        "model_instance_id": model_instance_id,
        "model_name": model_name,
        "error_code": error_code,
    }


async def run_dsh_e2e_model_test(
    model_id: str,
    main_id: str = "",
    prompt: str | None = None,
    timeout_seconds: float = 60.0,
) -> dict[str, Any]:
    started = time.monotonic()
    resolved = await _resolve_instance(model_id, main_id)
    if not resolved:
        return build_result(
            ok=False, stage="config", message="Model instance not found",
            latency_ms=int((time.monotonic() - started) * 1000), error_code="model_not_found",
        )
    instance_id, tenant_id, model_name = resolved
    cfg = await get_model_config(instance_id, str((await _instance_main_id(instance_id)) or tenant_id))
    if cfg is None:
        return build_result(
            ok=False, stage="config", message="Model configuration is unavailable",
            model_instance_id=instance_id, model_name=model_name, error_code="model_config_missing",
        )
    tenant_id = str(cfg.get("main_id") or tenant_id)
    model_name = str(cfg.get("model_name") or model_name)
    base_result = {"model_instance_id": instance_id, "model_name": model_name}

    settings = get_settings()
    transport = HttpKernelHostTransport(
        settings.DSH_RUNTIME_HOST_URL,
        timeout_seconds=30.0,
        startup_timeout_seconds=90.0,
        access_token=settings.DSH_RUNTIME_HOST_TOKEN,
    )
    gateway = DshAgentKernelGateway(transport, profile_resolver=None)
    runtime_id: str | None = None
    session_id: str | None = None
    try:
        try:
            health = await asyncio.wait_for(transport.request("GET", "/health"), timeout=10.0)
            if health.get("ok") is not True:
                raise DshTransportError("DSH host health check failed")
        except Exception as exc:
            return build_result(
                ok=False, stage="dsh_runtime", message=f"DSH Runtime Host unreachable: {type(exc).__name__}",
                latency_ms=int((time.monotonic() - started) * 1000),
                error_code="dsh_host_unreachable", **base_result,
            )

        compiler = ModelProfileCompiler(MongoModelCatalog())
        profile = await compiler.compile(tenant_id=tenant_id, model_instance_id=instance_id)
        store = MongoRuntimeProfileStore()
        await store.publish(profile, actor_id="model-e2e-test")
        secret = str(settings.DSH_MODEL_GATEWAY_SIGNING_SECRET or settings.ASKAI_ADMIN_JWT_SECRET or "")
        resolver = RuntimeProfileResolver(
            store,
            ModelGatewayTokenService(secret),
            gateway_url=settings.DSH_MODEL_GATEWAY_URL,
            tool_token_service=ToolGatewayTokenService(secret),
            tool_gateway_url=settings.DSH_TOOL_GATEWAY_URL,
            bundle_gateway_url=settings.DSH_TOOL_GATEWAY_URL.removesuffix("/tools") + "/skill-bundles",
            plugin_gateway_url=settings.DSH_TOOL_GATEWAY_URL.removesuffix("/tools") + "/plugin-archives",
        )
        gateway._profile_resolver = resolver

        runtime = await gateway.create_runtime(CreateRuntimeRequest(
            tenant_id=tenant_id,
            profile_version=profile.profile_version,
            isolation_key=f"model-e2e-test:{uuid4()}",
        ))
        runtime_id = runtime.runtime_id
        session = await gateway.create_session(CreateSessionRequest(
            runtime_id=runtime_id,
            session_spec=SessionSpec(
                conversation_id=f"model-e2e-test-{uuid4()}",
                tenant_id=tenant_id,
                user_id="model-e2e-test",
                profile_version=profile.profile_version,
            ),
        ))
        session_id = session.session_id
        await gateway.send(SendRequest(
            session_id=session_id,
            request_id=f"e2e-{uuid4()}",
            mode=SendMode.FOLLOWUP,
            content=[ContentBlock(type="text", data={"text": (prompt or DEFAULT_PROMPT)[:200]})],
        ))

        text_parts: list[str] = []
        failure: dict[str, Any] | None = None

        async def consume() -> None:
            nonlocal failure
            async for event in gateway.subscribe(session_id):
                if event.type in {"agent.message.delta", "assistant.delta"}:
                    t = str((event.payload.get("chunk") or {}).get("text") or "")
                    if t and (event.payload.get("chunk") or {}).get("type") == "text-delta":
                        text_parts.append(t)
                elif event.type == "agent.message.completed":
                    content = (event.payload.get("message") or {}).get("content")
                    if isinstance(content, list):
                        text_parts.append("".join(str(b.get("text") or "") for b in content if isinstance(b, dict) and b.get("type") == "text"))
                    elif isinstance(content, str):
                        text_parts.append(content)
                elif event.type in {"model.request.failed", "runtime.failed"}:
                    failure = dict(event.payload)
                    return
                elif event.type == "turn.completed":
                    return

        try:
            await asyncio.wait_for(consume(), timeout=timeout_seconds)
        except asyncio.TimeoutError:
            return build_result(
                ok=False, stage="model_provider", message=f"Timed out after {int(timeout_seconds)}s",
                reply="".join(text_parts), latency_ms=int((time.monotonic() - started) * 1000),
                error_code="timeout", **base_result,
            )

        reply = "".join(text_parts).strip()
        latency_ms = int((time.monotonic() - started) * 1000)
        if failure is not None or not reply:
            code = str((failure or {}).get("code") or "empty_model_response")
            msg = str((failure or {}).get("message") or "Model returned no reply")
            return build_result(
                ok=False, stage=_stage_for_failure(code, msg), message=msg[:400], reply=reply,
                latency_ms=latency_ms, error_code=code, **base_result,
            )
        return build_result(ok=True, stage="completed", message="ok", reply=reply, latency_ms=latency_ms, **base_result)
    except Exception as exc:
        text = f"{type(exc).__name__}: {exc}"[:400]
        stage = "dsh_runtime" if "runtime host" in text.lower() or "dsh transport" in type(exc).__module__.lower() else "model_provider"
        return build_result(
            ok=False, stage=stage, message=text, latency_ms=int((time.monotonic() - started) * 1000),
            error_code="dsh_transport_error" if stage == "dsh_runtime" else "e2e_test_failed", **base_result,
        )
    finally:
        if runtime_id:
            try:
                await gateway.dispose_runtime(runtime_id)
            except Exception:
                pass
        try:
            await transport.close()
        except Exception:
            pass


async def _instance_main_id(instance_id: str) -> str | None:
    try:
        row = await get_db().admin_model_instances.find_one({"_id": ObjectId(instance_id)}, {"main_id": 1})
    except InvalidId:
        return None
    return str(row.get("main_id") or "") if row else None
