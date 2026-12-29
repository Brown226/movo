"""Warm the provider's prefix cache for the DSH conversation prompt.

DSH Host builds the system prompt and the tool schemas; the model gateway
relays them to the configured provider on every turn. Providers with
automatic prefix (KV) caching only discount tokens that repeat an
already-seen prefix, so the first turn of a fresh conversation pays full
cold prefill unless a request carrying the same system + tools was sent
shortly before. That prefix is stable across conversations, so we remember
the last one per model instance and let ``/api/chat/prewarm`` replay it with
a tiny user message while the user is still typing.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from time import monotonic
from typing import Any

LOG = logging.getLogger(__name__)

# A replay is only useful while the provider's cache entry is fresh; the
# cooldown also bounds the extra provider calls a page-reload loop can make.
WARM_COOLDOWN_SECONDS = 180.0
SNAPSHOT_TTL_SECONDS = 3600.0
WARM_TIMEOUT_SECONDS = 15.0
_WARM_MAX_TOKENS = 8
_WARM_USER_TEXT = "hi"


@dataclass(frozen=True)
class PromptPrefix:
    system: str
    tools: tuple[dict[str, Any], ...]
    captured_at: float


class PromptPrefixCache:
    def __init__(self) -> None:
        self._prefixes: dict[tuple[str, str], PromptPrefix] = {}
        self._warmed_at: dict[tuple[str, str], float] = {}
        self._inflight: set[tuple[str, str]] = set()

    def remember(
        self,
        tenant_id: str,
        model_instance_id: str,
        *,
        system: str,
        tools: list[dict[str, Any]] | None,
    ) -> None:
        if not tenant_id or not model_instance_id or not system:
            return
        self._prefixes[(tenant_id, model_instance_id)] = PromptPrefix(
            system=system,
            tools=tuple(tools or ()),
            captured_at=monotonic(),
        )

    def snapshot(self, tenant_id: str, model_instance_id: str) -> PromptPrefix | None:
        key = (tenant_id, model_instance_id)
        prefix = self._prefixes.get(key)
        if prefix is None:
            return None
        if monotonic() - prefix.captured_at > SNAPSHOT_TTL_SECONDS:
            self._prefixes.pop(key, None)
            return None
        return prefix

    def claim(self, tenant_id: str, model_instance_id: str) -> bool:
        """Reserve the single warm slot for this model within the cooldown."""
        key = (tenant_id, model_instance_id)
        if key in self._inflight:
            return False
        now = monotonic()
        if now - self._warmed_at.get(key, 0.0) < WARM_COOLDOWN_SECONDS:
            return False
        self._inflight.add(key)
        self._warmed_at[key] = now
        return True

    def release(self, tenant_id: str, model_instance_id: str) -> None:
        self._inflight.discard((tenant_id, model_instance_id))

    def reset(self) -> None:
        self._prefixes.clear()
        self._warmed_at.clear()
        self._inflight.clear()


prompt_prefix_cache = PromptPrefixCache()


def remember_provider_prefix(
    tenant_id: str,
    model_instance_id: str,
    messages: list[Any],
    tools: list[dict[str, Any]] | None,
) -> None:
    """Record the exact system message + provider tools a turn just used."""
    system = ""
    if messages:
        first = messages[0]
        content = getattr(first, "content", "")
        if getattr(first, "role", None) == "system" and isinstance(content, str):
            system = content
    prompt_prefix_cache.remember(
        tenant_id, model_instance_id, system=system, tools=tools,
    )


async def warm_model_prefix(tenant_id: str, model_instance_id: str) -> bool:
    """Replay the last system + tools prefix so the provider caches it.

    Best effort: goes straight to the configured OpenAI-compatible provider
    (no InstrumentedLLMClient, so no usage/quota bookkeeping) and gives up at
    the first streamed chunk or after ``WARM_TIMEOUT_SECONDS``.
    """
    prefix = prompt_prefix_cache.snapshot(tenant_id, model_instance_id)
    if prefix is None:
        return False
    if not prompt_prefix_cache.claim(tenant_id, model_instance_id):
        return False
    client: Any = None
    try:
        from app.llm.configured_models import get_model_config
        from app.llm.providers.default_openai import DefaultOpenAIClient

        config = await get_model_config(model_instance_id, tenant_id)
        if config is None:
            return False
        if str(config.get("provider_type") or "openai_compatible") == "azure_openai":
            return False
        model_name = str(config.get("model_name") or "")
        client = DefaultOpenAIClient(
            api_key=str(config.get("api_key") or ""),
            base_url=str(config.get("base_url") or "").rstrip("/"),
            model=model_name,
            streaming=True,
        )
        messages = [
            {"role": "system", "content": prefix.system},
            {"role": "user", "content": _WARM_USER_TEXT},
        ]
        kwargs: dict[str, Any] = {"max_tokens": _WARM_MAX_TOKENS}
        if prefix.tools:
            kwargs["tools"] = list(prefix.tools)
            kwargs["tool_choice"] = "auto"
        await _prime(client, model_name, messages, kwargs)
        LOG.info(
            "chat prewarm model prefix warmed tenant_id=%s model_id=%s tools=%d",
            tenant_id, model_instance_id, len(prefix.tools),
        )
        return True
    except Exception as exc:  # noqa: BLE001 - warm-up must never break prewarm
        LOG.info(
            "chat prewarm model prefix warm skipped tenant_id=%s model_id=%s error=%s",
            tenant_id, model_instance_id, type(exc).__name__,
        )
        return False
    finally:
        prompt_prefix_cache.release(tenant_id, model_instance_id)
        if client is not None:
            try:
                await client.client.close()
            except Exception:  # noqa: BLE001
                pass


async def _prime(
    client: Any,
    model_name: str,
    messages: list[dict[str, Any]],
    kwargs: dict[str, Any],
) -> None:
    async def consume() -> None:
        stream = await client.client.chat.completions.create(
            model=model_name, messages=messages, stream=True, **kwargs,
        )
        try:
            async for _ in stream:
                break
        finally:
            await stream.close()

    await asyncio.wait_for(consume(), timeout=WARM_TIMEOUT_SECONDS)