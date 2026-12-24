from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from bson import ObjectId

from app.services import model_e2e_test as m


class FakeTransport:
    def __init__(self, healthy=True):
        self.healthy = healthy
        self.closed = False
        self.disposed = []

    async def request(self, method, path, **kwargs):
        if method == "GET" and path == "/health":
            if not self.healthy:
                raise RuntimeError("connect ECONNREFUSED 127.0.0.1:8101")
            return {"ok": True, "kernel": "dsh"}
        return {}

    async def close(self):
        self.closed = True


def _fake_event(etype, payload):
    return SimpleNamespace(type=etype, payload=payload)


def _patch_common(monkeypatch, transport, events):
    oid = ObjectId()

    async def fake_resolve(_model_id, _main_id):
        return str(oid), "tenant-a", "model-x"

    monkeypatch.setattr(m, "_resolve_instance", fake_resolve)
    monkeypatch.setattr(m, "_instance_main_id", lambda _i: asyncio.sleep(0, result="tenant-a"))
    monkeypatch.setattr(m, "get_model_config", lambda *a, **k: asyncio.sleep(0, result={"main_id": "tenant-a", "model_name": "model-x"}))
    monkeypatch.setattr(m, "HttpKernelHostTransport", lambda *a, **k: transport)

    class FakeCompiler:
        def __init__(self, *_a, **_k):
            pass

        async def compile(self, **_k):
            return SimpleNamespace(profile_version="pv-test")

    monkeypatch.setattr(m, "ModelProfileCompiler", FakeCompiler)
    monkeypatch.setattr(m, "MongoRuntimeProfileStore", lambda: SimpleNamespace(publish=lambda *a, **k: asyncio.sleep(0)))
    monkeypatch.setattr(m, "RuntimeProfileResolver", lambda *a, **k: object())
    monkeypatch.setattr(m, "ModelGatewayTokenService", lambda *a, **k: object())
    monkeypatch.setattr(m, "ToolGatewayTokenService", lambda *a, **k: object())
    monkeypatch.setattr(m, "get_settings", lambda: SimpleNamespace(
        DSH_RUNTIME_HOST_URL="http://localhost:8101", DSH_RUNTIME_HOST_TOKEN="tok",
        DSH_MODEL_GATEWAY_SIGNING_SECRET="secret-1234567890", ASKAI_ADMIN_JWT_SECRET="",
        DSH_MODEL_GATEWAY_URL="http://host.docker.internal:8000/internal/dsh/model/generate",
        DSH_TOOL_GATEWAY_URL="http://host.docker.internal:8000/internal/dsh/tools",
    ))

    class FakeGateway:
        def __init__(self, *_a, **_k):
            self._profile_resolver = None

        async def create_runtime(self, req):
            return SimpleNamespace(runtime_id="rt-1")

        async def create_session(self, req):
            return SimpleNamespace(session_id="sess-1")

        async def send(self, req):
            return "req-1"

        async def subscribe(self, session_id):
            for e in events:
                yield e

        async def dispose_runtime(self, runtime_id):
            transport.disposed.append(runtime_id)

    monkeypatch.setattr(m, "DshAgentKernelGateway", FakeGateway)


def test_e2e_success(monkeypatch):
    t = FakeTransport(healthy=True)
    _patch_common(monkeypatch, t, [
        _fake_event("agent.message.completed", {"message": {"content": [{"type": "text", "text": "PONG"}]}}),
        _fake_event("turn.completed", {}),
    ])
    r = asyncio.run(m.run_dsh_e2e_model_test("id", timeout_seconds=5))
    assert r["ok"] is True and r["stage"] == "completed" and r["reply_preview"] == "PONG"
    assert t.disposed == ["rt-1"] and t.closed is True


def test_e2e_host_unreachable(monkeypatch):
    t = FakeTransport(healthy=False)
    _patch_common(monkeypatch, t, [])
    r = asyncio.run(m.run_dsh_e2e_model_test("id", timeout_seconds=5))
    assert r["ok"] is False and r["stage"] == "dsh_runtime" and r["error_code"] == "dsh_host_unreachable"
    assert t.closed is True


def test_e2e_callback_failure_stage(monkeypatch):
    t = FakeTransport(healthy=True)
    _patch_common(monkeypatch, t, [
        _fake_event("model.request.failed", {"code": "MODEL_CALLBACK_UNREACHABLE", "message": "MODEL_CALLBACK_UNREACHABLE"}),
    ])
    r = asyncio.run(m.run_dsh_e2e_model_test("id", timeout_seconds=5))
    assert r["ok"] is False and r["stage"] == "model_gateway_callback"


def test_e2e_timeout(monkeypatch):
    class HangGateway:
        def __init__(self, *_a, **_k):
            self._profile_resolver = None

        async def create_runtime(self, req):
            return SimpleNamespace(runtime_id="rt-2")

        async def create_session(self, req):
            return SimpleNamespace(session_id="sess-2")

        async def send(self, req):
            return "req"

        async def subscribe(self, session_id):
            await asyncio.sleep(10)
            yield _fake_event("turn.completed", {})

        async def dispose_runtime(self, runtime_id):
            pass

    t = FakeTransport(healthy=True)
    _patch_common(monkeypatch, t, [])
    monkeypatch.setattr(m, "DshAgentKernelGateway", HangGateway)
    r = asyncio.run(m.run_dsh_e2e_model_test("id", timeout_seconds=0.1))
    assert r["ok"] is False and r["error_code"] == "timeout"
