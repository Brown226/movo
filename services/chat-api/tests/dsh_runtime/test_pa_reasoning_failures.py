from __future__ import annotations

import asyncio
from types import SimpleNamespace

from app.dsh_runtime.events.failure_details import classify_public_failure, terminal_failure
from app.dsh_runtime.event_mapper import DshEventMapper
from app.dsh_runtime.events.projection import KernelEventProjector
from app.dsh_runtime.contracts import KernelEventEnvelope, KernelEventSource
from app.dsh_runtime.model_gateway.service import ModelGatewayRequest, ModelGatewayService
from app.dsh_runtime.model_gateway.token import ModelGatewayClaims
from app.llm.providers.default_openai import DefaultOpenAIClient
from app.llm.types import LLMResponse, Message, Role
from datetime import datetime, timezone


def test_default_openai_nonstream_extracts_reasoning():
    client = object.__new__(DefaultOpenAIClient)
    client.model = "test-model"
    client.reasoning_body = {}

    class FakeCompletions:
        async def create(self, **_kwargs):
            msg = SimpleNamespace(role="assistant", content="answer", tool_calls=None, model_extra={"reasoning_content": "step 1 think"})
            usage = SimpleNamespace(prompt_tokens=5, completion_tokens=3, total_tokens=8)
            return SimpleNamespace(choices=[SimpleNamespace(message=msg)], usage=usage, model_dump=lambda: {})

    client.client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    resp = asyncio.run(client.ainvoke([Message(role=Role.USER, content="hi")]))
    assert resp.content == "answer"
    assert resp.reasoning_content == "step 1 think"


def test_default_openai_stream_extracts_reasoning_and_text():
    client = object.__new__(DefaultOpenAIClient)
    client.model = "test-model"
    client.reasoning_body = {}

    def chunk(delta):
        return SimpleNamespace(usage=None, choices=[SimpleNamespace(finish_reason=None, delta=SimpleNamespace(role="assistant", content=delta.get("content"), tool_calls=None, reasoning_content=delta.get("reasoning_content")))], model_dump=lambda: {})

    class FakeCompletions:
        async def create(self, **_kwargs):
            async def gen():
                yield chunk({"reasoning_content": "thinking..."})
                yield chunk({"content": "hello"})
            return gen()

    client.client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))

    async def collect():
        return [item async for item in client.astream([Message(role=Role.USER, content="hi")])]

    items = asyncio.run(collect())
    assert "".join(i.reasoning_content for i in items) == "thinking..."
    assert "".join(str(i.content or "") for i in items) == "hello"


def test_gateway_stream_yields_reasoning_and_text(monkeypatch):
    from app.dsh_runtime.model_gateway import service as svc

    async def noop(*_a, **_k):
        return None
    monkeypatch.setattr(svc, "visible_tools", lambda tools, **_k: asyncio.sleep(0, result=tools or []))
    monkeypatch.setattr(svc, "with_reference", lambda req, claims, messages: asyncio.sleep(0, result=messages))
    monkeypatch.setattr(svc, "check_tool_budget", lambda *a, **k: None)
    monkeypatch.setattr(svc, "log_tool_offer", lambda **k: None)
    monkeypatch.setattr(svc, "log_tool_result", lambda **k: None)

    class FakeClient:
        async def astream(self, messages, **kwargs):
            yield LLMResponse(message=Message(role=Role.ASSISTANT, content="", reasoning_content="先分析"))
            yield LLMResponse(message=Message(role=Role.ASSISTANT, content="回答"))

    async def factory(*_args):
        return FakeClient()

    request = ModelGatewayRequest(
        profileVersion="profile-a", modelInstanceId="model-a",
        provider="askai-model-gateway", model="test-model",
        messages=[{"role": "user", "content": "hi"}],
    )
    claims = ModelGatewayClaims(
        tenant_id="tenant-a", profile_version="profile-a", model_instance_id="model-a",
        issued_at=1, expires_at=9999999999,
    )
    events = asyncio.run(_collect_service_events(svc, factory, request, claims))
    types = [e["type"] for e in events]
    assert "reasoning-delta" in types and "text-delta" in types and "finish" in types
    assert next(e["text"] for e in events if e["type"] == "reasoning-delta") == "先分析"


async def _collect_service_events(svc, factory, request, claims):
    stream = await svc.ModelGatewayService(factory).stream(request, claims)
    return [e async for e in stream]


def _env(event_type: str, cursor: int, payload: dict) -> KernelEventEnvelope:
    return KernelEventEnvelope(
        event_id=f"r:s:{cursor}", runtime_id="r", session_id="s", profile_version="p",
        cursor=cursor, type=event_type, occurred_at=datetime.now(timezone.utc), payload=payload,
        source=KernelEventSource(kernel_version="0.3", native_event_type="assistant/chunk"),
    )


def test_projection_reasoning_deltas_and_final_answer_not_lost():
    p = KernelEventProjector()
    e1 = p.project(_env("agent.message.delta", 1, {"turn": 1, "step": 1, "chunk": {"type": "reasoning-delta", "text": "先想"}}), message_id="m1")
    e2 = p.project(_env("agent.message.delta", 2, {"turn": 1, "step": 1, "chunk": {"type": "reasoning-delta", "text": "一下"}}), message_id="m1")
    assert e1["item_kind"] == "reasoning" and e1["type"] == "item.delta" and e1["payload"]["text"] == "先想"
    assert e2["item_id"] == e1["item_id"]
    done = p.project(_env("agent.message.completed", 3, {
        "turn": 1, "step": 1,
        "message": {"role": "assistant", "content": [{"type": "reasoning", "text": "先想一下"}, {"type": "text", "text": "最终回答"}]},
    }), message_id="m1")
    assert done["item_kind"] == "final_answer" and done["payload"]["text"] == "最终回答"


def test_projection_reasoning_only_no_empty_final_answer():
    p = KernelEventProjector()
    done = p.project(_env("agent.message.completed", 1, {
        "turn": 1, "step": 1,
        "message": {"role": "assistant", "content": [{"type": "reasoning", "text": "仅思考"}]},
    }), message_id="m1")
    assert done["item_kind"] == "reasoning" and done["type"] == "item.completed"


def test_failure_layering_codes():
    c1 = classify_public_failure("connect ECONNREFUSED 127.0.0.1:8000")
    assert c1 and c1[0] == "MODEL_CALLBACK_UNREACHABLE"
    c2 = classify_public_failure("connect ECONNREFUSED 1.2.3.4:443")
    assert c2 and c2[0] == "MODEL_PROVIDER_UNREACHABLE"
    assert classify_public_failure("context_window_exceeded: maximum context length") is None

    p = KernelEventProjector()
    proj = p.project(_env("model.request.failed", 5, {"code": "askai_model_gateway_error", "message": "connect ECONNREFUSED 127.0.0.1:8000"}), message_id="m1")
    assert proj["payload"]["code"] == "MODEL_CALLBACK_UNREACHABLE"
    term = terminal_failure({"kind": "error", "error": {"message": "connect ECONNREFUSED 127.0.0.1:8000"}})
    assert term["code"] == "MODEL_CALLBACK_UNREACHABLE" and term["retryable"] is True


def test_event_mapper_respects_retryable_bool():
    mapper = DshEventMapper(kernel_version="0.3")
    ev = mapper.map_event({
        "cursor": 3, "nativeType": "assistant/chunk", "time": 1700000000000,
        "data": {"chunk": {"type": "finish", "reason": {"kind": "error", "failure": {
            "code": "MODEL_PROVIDER_FAILED", "message": "some error", "retryable": False,
        }}}},
    }, runtime_id="r", session_id="s", profile_version="p")
    assert ev.type == "model.request.failed" and ev.payload["retryable"] is False
