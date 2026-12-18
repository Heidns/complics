"""One OpenAI-compatible streaming client for every provider.

LLM_PROVIDERS sets the order, e.g. `groq,gemini` (production) or `ollama` (local).
A provider that fails before its first token (rate limit, 5xx, timeout, refused
connection) hands over to the next one. After the first token there is no fallback:
the answer would mix two models.

`fake` is a deterministic provider for tests and the memory test; it never makes a
network call.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

import httpx2 as httpx

# Paid-tier list prices in USD per million tokens (input, output), for the cost-per-query
# metric; the free tiers make the real cost $0. Only prices read from a source go here.
# gemini-3.5-flash-lite: https://aistudio.google.com/docs/pricing, read 2026-12-19.
# Groq's pricing page did not list per-model prices when checked, so Groq models have
# no entry and report cost as unknown.
PRICES: dict[str, tuple[float, float]] = {"gemini-3.5-flash-lite": (0.30, 2.50)}


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    model: str
    api_key: str | None
    extra: dict[str, Any] = field(default_factory=dict[str, Any])


def _model_extra(provider: str, model: str) -> dict[str, Any]:
    """Keep reasoning short: it costs tokens against small per-minute limits."""
    if provider == "groq" and model.startswith("qwen/"):
        return {"reasoning_format": "hidden"}
    if provider == "groq" and model.startswith("openai/gpt-oss"):
        return {"reasoning_effort": "low", "include_reasoning": False}
    if provider == "gemini" and os.environ.get("GEMINI_REASONING"):
        # Flash (non-lite) models timed out at 40 s with any reasoning setting in Phase 3
        # tests; the lite default answers in about 5 s and needs no setting.
        return {"reasoning_effort": os.environ["GEMINI_REASONING"]}
    return {}


def provider_from_env(name: str) -> Provider:
    env = os.environ
    if name == "groq":
        model = env.get("GROQ_MODEL", "qwen/qwen3.8-27b")
        return Provider(
            name,
            "https://api.groq.com/openai/v1",
            model,
            env.get("GROQ_API_KEY"),
            _model_extra(name, model),
        )
    if name == "gemini":
        model = env.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
        return Provider(
            name,
            "https://generativelanguage.googleapis.com/v1beta/openai",
            model,
            env.get("GEMINI_API_KEY"),
            _model_extra(name, model),
        )
    if name == "ollama":
        host = env.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        return Provider(name, f"{host}/v1", env.get("OLLAMA_MODEL", "mistral"), "ollama")
    if name == "fake":
        return Provider(name, "", "fake", None)
    msg = f"unknown provider {name!r} in LLM_PROVIDERS"
    raise ValueError(msg)


def providers_from_env() -> list[Provider]:
    names = [n.strip() for n in os.environ.get("LLM_PROVIDERS", "groq,gemini").split(",")]
    return [provider_from_env(n) for n in names if n]


@dataclass
class Usage:
    provider: str = ""
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    estimated: bool = False
    fallbacks: list[str] = field(default_factory=list[str])

    @property
    def cost_usd(self) -> float | None:
        price = PRICES.get(self.model)
        if price is None:
            return None if self.model else 0.0
        return (self.prompt_tokens * price[0] + self.completion_tokens * price[1]) / 1e6


class ProviderError(RuntimeError):
    """Every provider failed before producing a token."""


RETRYABLE = {408, 409, 425, 429, 500, 502, 503, 504}
MAX_COOLDOWN = 24 * 3600.0


def _retry_after(response: httpx.Response | None) -> float:
    """Seconds a 429 asks us to wait (Retry-After header), default 60."""
    if response is None:
        return 60.0
    try:
        return min(MAX_COOLDOWN, max(1.0, float(response.headers.get("retry-after", "60"))))
    except ValueError:
        return 60.0


class LLMClient:
    def __init__(self, providers: list[Provider], timeout: float = 60.0) -> None:
        self.providers = providers
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=10.0))
        # A provider that answered 429 is skipped until its Retry-After passes, so once
        # Groq's 100-a-day quota is spent, overflow goes straight to the next provider.
        self.cooldown_until: dict[str, float] = {}

    async def aclose(self) -> None:
        await self.client.aclose()

    async def stream(
        self, messages: list[dict[str, str]], usage: Usage, max_tokens: int = 700
    ) -> AsyncIterator[str]:
        errors: list[str] = []
        for provider in self.providers:
            wait = self.cooldown_until.get(provider.name, 0.0) - time.monotonic()
            if wait > 0:
                errors.append(f"{provider.name}: cooling down {wait:.0f}s after 429")
                continue
            started = False
            try:
                async for piece in self._stream_one(provider, messages, usage, max_tokens):
                    if not started:
                        started = True
                        usage.provider, usage.model = provider.name, provider.model
                        usage.fallbacks = errors.copy()
                    yield piece
                if started:
                    return
                errors.append(f"{provider.name}: empty response")
            except (httpx.HTTPStatusError, httpx.TransportError) as err:
                if started:
                    raise
                response = getattr(err, "response", None)
                status = getattr(response, "status_code", None)
                if status == 429:
                    self.cooldown_until[provider.name] = time.monotonic() + _retry_after(response)
                if status is not None and status not in RETRYABLE:
                    errors.append(f"{provider.name}: HTTP {status}")
                else:
                    errors.append(f"{provider.name}: {type(err).__name__} {status or ''}".strip())
        raise ProviderError("; ".join(errors) or "no providers configured")

    async def _stream_one(
        self, p: Provider, messages: list[dict[str, str]], usage: Usage, max_tokens: int
    ) -> AsyncIterator[str]:
        if p.name == "fake":
            async for piece in _fake_stream(messages, usage):
                yield piece
            return
        if not p.api_key:
            raise httpx.ConnectError(f"{p.name}: no API key")
        body: dict[str, Any] = {
            "model": p.model,
            "messages": messages,
            "temperature": 0,
            "max_tokens": max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
            **p.extra,
        }
        headers = {"Authorization": f"Bearer {p.api_key}"}
        got_usage = False
        text_len = 0
        async with self.client.stream(
            "POST", f"{p.base_url}/chat/completions", json=body, headers=headers
        ) as resp:
            if resp.status_code >= 400:
                await resp.aread()
                resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                event: dict[str, Any] = json.loads(data)
                if event.get("usage"):
                    u = event["usage"]
                    usage.prompt_tokens = int(u.get("prompt_tokens") or 0)
                    usage.completion_tokens = int(u.get("completion_tokens") or 0)
                    got_usage = True
                choices: list[dict[str, Any]] = event.get("choices") or []
                for choice in choices:
                    delta: dict[str, Any] = choice.get("delta") or {}
                    piece = delta.get("content")
                    if isinstance(piece, str) and piece:
                        text_len += len(piece)
                        yield piece
        if not got_usage:
            usage.prompt_tokens = sum(len(m["content"]) for m in messages) // 4
            usage.completion_tokens = text_len // 4
            usage.estimated = True


async def _fake_stream(messages: list[dict[str, str]], usage: Usage) -> AsyncIterator[str]:
    """Cite passage [1] twice, one word at a time, like a real stream."""
    text = (
        "According to the first passage, the provision applies as stated [1]. "
        "The same passage sets out the conditions [1]."
    )
    usage.prompt_tokens = sum(len(m["content"]) for m in messages) // 4
    usage.completion_tokens = len(text) // 4
    for word in text.split(" "):
        yield word + " "
    time.sleep(0)
