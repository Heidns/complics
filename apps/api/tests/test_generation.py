"""Gate 3 verifier, provider fallback, limits and the embedding cache key."""

import asyncio
import json

import httpx2 as httpx

from complics_api.generation.llm import LLMClient, Provider, ProviderError, Usage
from complics_api.generation.verifier import SentenceVerifier
from complics_api.service.embedcache import normalise
from complics_api.service.limits import DailyBudget, TokenBucket


def feed_all(v: SentenceVerifier, pieces: list[str]) -> list[str]:
    out = [s.text for p in pieces for s in v.feed(p)]
    return out + [s.text for s in v.finish()]


def test_sentences_are_sent_only_with_valid_citations() -> None:
    v = SentenceVerifier(n_passages=3)
    pieces = [
        "Under s. 164",
        "(2) a director is disqualified [1]. ",
        "This is ",
        "unsupported. ",
        "Notice is 21 days [2][7]. Last one [3]",
    ]
    sent = feed_all(v, pieces)
    assert sent == [
        "Under s. 164(2) a director is disqualified [1].",
        "Notice is 21 days [2].",
        "Last one [3]",
    ]
    assert v.held == ["This is unsupported."]
    assert v.removed_markers == 1


def test_sentinel_is_never_sent() -> None:
    v = SentenceVerifier(n_passages=3)
    assert feed_all(v, ["INSUFFI", "CIENT_CON", "TEXT"]) == []
    assert v.abstained


def test_decimal_and_abbreviation_do_not_split() -> None:
    v = SentenceVerifier(n_passages=2)
    sent = feed_all(v, ["A fee of Rs. 100 applies, i.e. per day [1]. Next [2]."])
    assert sent == ["A fee of Rs. 100 applies, i.e. per day [1].", "Next [2]."]


def _sse(text: str) -> bytes:
    chunks: list[dict[str, object]] = [
        {"choices": [{"delta": {"content": w + " "}}]} for w in text.split()
    ]
    chunks.append({"choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 3}})
    return "".join(f"data: {json.dumps(c)}\n\n" for c in chunks).encode() + b"data: [DONE]\n\n"


def test_fallback_to_next_provider_on_rate_limit() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "groq" in str(request.url):
            return httpx.Response(429, json={"error": "rate limited"})
        return httpx.Response(200, content=_sse("Answer [1]."))

    client = LLMClient(
        [
            Provider("groq", "https://groq.test/v1", "m", "k"),
            Provider("gemini", "https://gem.test/v1", "g", "k"),
        ]
    )
    client.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    usage = Usage()

    async def run() -> str:
        return "".join([p async for p in client.stream([{"role": "user", "content": "q"}], usage)])

    assert asyncio.run(run()).strip() == "Answer [1]."
    assert usage.provider == "gemini"
    assert usage.fallbacks == ["groq: HTTPStatusError 429"]
    assert (usage.prompt_tokens, usage.completion_tokens) == (10, 3)
    # Groq is now cooling down: the next call goes straight to Gemini.
    usage2 = Usage()

    async def run2() -> str:
        return "".join([p async for p in client.stream([{"role": "user", "content": "q"}], usage2)])

    assert asyncio.run(run2()).strip() == "Answer [1]."
    assert usage2.fallbacks[0].startswith("groq: cooling down")


def test_all_providers_failing_raises() -> None:
    client = LLMClient([Provider("groq", "https://groq.test/v1", "m", "k")])
    client.client = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(503)))

    async def run() -> None:
        async for _ in client.stream([{"role": "user", "content": "q"}], Usage()):
            pass

    try:
        asyncio.run(run())
    except ProviderError as err:
        assert "groq" in str(err)
    else:
        raise AssertionError("expected ProviderError")


def test_token_bucket_and_budget() -> None:
    bucket = TokenBucket(rate_per_min=6, burst=2)
    assert bucket.allow("ip", now=0)[0]
    assert bucket.allow("ip", now=0)[0]
    ok, wait = bucket.allow("ip", now=0)
    assert not ok and 9 < wait <= 10
    assert bucket.allow("ip", now=10)[0]
    budget = DailyBudget(limit=1)
    assert budget.take()
    assert not budget.take()


def test_normalise() -> None:
    assert normalise("  What is Section 164(2)?? ") == "what is section 164(2)"


def test_embedding_cap_policy() -> None:
    from complics_api.service.embedcache import EmbeddingCache, EmbeddingUnavailableError

    class Broken:
        name = "broken"

        def embed_documents(self, texts: list[str]) -> list[object]:
            raise RuntimeError("quota")

        def embed_query(self, text: str) -> object:
            raise RuntimeError("quota")

    busy = EmbeddingCache(Broken(), [], on_unavailable="busy")  # type: ignore[arg-type]
    try:
        asyncio.run(busy.embed("a new question"))
    except EmbeddingUnavailableError:
        pass
    else:
        raise AssertionError("expected EmbeddingUnavailableError")
    fallback = EmbeddingCache(Broken(), [], on_unavailable="bm25")  # type: ignore[arg-type]
    assert asyncio.run(fallback.embed("a new question")) is None
    assert fallback.quota_hits == 1
