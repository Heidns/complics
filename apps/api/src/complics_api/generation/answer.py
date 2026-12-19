"""The answer pipeline: retrieve -> gate 1 -> expand -> generate -> gates 2 and 3.

`answer_events` yields the events the SSE endpoint sends, in order:
  sources   the passages, before any text, so citation cards can render first
  sentence  one verified sentence at a time (gate 3)
  done      verified citations, abstention, held-back count, latency, tokens, cost
"""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

from starlette.concurrency import run_in_threadpool

from complics_api.generation.llm import LLMClient, ProviderError, Usage
from complics_api.generation.prompts import Passage, build_messages
from complics_api.generation.verifier import SentenceVerifier
from complics_api.ingest.paths import ROOT
from complics_api.retrieval.embed import Vector
from complics_api.retrieval.pipeline import RetrievalConfig, RetrievalResult, Retriever
from complics_api.service.embedcache import EmbeddingUnavailableError

GATES_FILE = ROOT / "eval" / "baseline" / "gates.json"
FINAL_CONFIG = RetrievalConfig("exact+bm25+dense+rerank")
NO_DENSE_CONFIG = RetrievalConfig("exact+bm25+rerank", {"exact": 3.0, "bm25": 1.0})
TOP_PASSAGES = 6
MAX_EXPANSIONS = 2
PASSAGE_CHARS = 1400

AbstainReason = Literal[
    "low_retrieval_score",
    "insufficient_context",
    "unsupported_answer",
    "provider_error",
    "busy",
]


@dataclass(frozen=True)
class Gates:
    rerank_threshold: float
    max_held_share: float = 0.5

    @classmethod
    def load(cls, path: Path = GATES_FILE) -> Gates:
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(float(data["rerank_threshold"]), float(data.get("max_held_share", 0.5)))


@dataclass
class Event:
    kind: Literal["sources", "sentence", "done"]
    data: dict[str, Any]


@dataclass
class Timer:
    start: float = field(default_factory=time.perf_counter)
    first_sentence_ms: float | None = None

    def ms(self) -> float:
        return round((time.perf_counter() - self.start) * 1000, 1)


EmbedFn = Callable[[str], Awaitable[Vector | None]]


class Answerer:
    def __init__(self, retriever: Retriever, llm: LLMClient, embed: EmbedFn, gates: Gates) -> None:
        self.retriever = retriever
        self.llm = llm
        self.embed = embed
        self.gates = gates

    async def events(self, question: str) -> AsyncIterator[Event]:
        timer = Timer()
        try:
            vector = await self.embed(question)
        except EmbeddingUnavailableError:
            # ADR 0003: the free embedding quota is spent for today.
            yield Event("sources", {"passages": [], "top_rerank_score": None, "dense": False})
            yield Event("done", self._done({}, timer, Usage(), None, "busy"))
            return
        config = FINAL_CONFIG if vector is not None else NO_DENSE_CONFIG
        result: RetrievalResult = await run_in_threadpool(
            self.retriever.retrieve, question, config, vector
        )
        passages = self._passages(result)
        top = result.top_rerank_score
        yield Event(
            "sources",
            {
                "passages": [asdict(p) for p in passages],
                "top_rerank_score": top,
                "dense": vector is not None,
            },
        )
        usage = Usage()
        done: dict[str, Any] = {"retrieval_ms": timer.ms()}

        # Gate 1: weak retrieval means no LLM call at all.
        if top is None or top < self.gates.rerank_threshold:
            yield Event("done", self._done(done, timer, usage, None, "low_retrieval_score"))
            return

        verifier = SentenceVerifier(len(passages))
        try:
            async for piece in self.llm.stream(build_messages(question, passages), usage):
                for sentence in verifier.feed(piece):
                    if timer.first_sentence_ms is None:
                        timer.first_sentence_ms = timer.ms()
                    yield Event("sentence", asdict(sentence))
        except ProviderError as err:
            done["provider_error"] = str(err)
            yield Event("done", self._done(done, timer, usage, verifier, "provider_error"))
            return
        for sentence in verifier.finish():
            if timer.first_sentence_ms is None:
                timer.first_sentence_ms = timer.ms()
            yield Event("sentence", asdict(sentence))

        reason: AbstainReason | None = None
        if verifier.abstained:
            reason = "insufficient_context"  # gate 2
        elif verifier.total == 0 or len(verifier.held) / verifier.total > (
            self.gates.max_held_share
        ):
            reason = "unsupported_answer"  # gate 3, answer level
        yield Event("done", self._done(done, timer, usage, verifier, reason))

    def _passages(self, result: RetrievalResult) -> list[Passage]:
        store = self.retriever.store
        chosen = [r.chunk_id for r in result.results[:TOP_PASSAGES]]
        # Expansion: sections the top passages cite (definitions, parent provisions).
        extra: list[str] = []
        for chunk_id in chosen[:3]:
            for target in store.refs_from_chunk(chunk_id):
                for cid in store.chunks_for(target)[:1]:
                    if cid not in chosen and cid not in extra:
                        extra.append(cid)
        chosen += extra[:MAX_EXPANSIONS]
        out: list[Passage] = []
        for i, cid in enumerate(chosen, start=1):
            c = store.by_id[cid]
            text = c.text if len(c.text) <= PASSAGE_CHARS else c.text[:PASSAGE_CHARS] + " ..."
            citation, url = store.node_meta.get(c.section_id, (c.heading.split(" > ")[-1], ""))
            out.append(Passage(i, cid, c.heading, text, citation, url))
        return out

    @staticmethod
    def _done(
        done: dict[str, Any],
        timer: Timer,
        usage: Usage,
        verifier: SentenceVerifier | None,
        reason: AbstainReason | None,
    ) -> dict[str, Any]:
        cited: list[int] = []
        if verifier is not None:
            for s in verifier.sent:
                cited.extend(n for n in s.citations if n not in cited)
        return done | {
            "abstained": reason is not None,
            "abstain_reason": reason,
            "citations": cited if reason is None else [],
            "sentences_sent": len(verifier.sent) if verifier else 0,
            "sentences_held": len(verifier.held) if verifier else 0,
            "markers_removed": verifier.removed_markers if verifier else 0,
            "first_sentence_ms": timer.first_sentence_ms,
            "total_ms": timer.ms(),
            "provider": usage.provider or None,
            "model": usage.model or None,
            "fallbacks": usage.fallbacks,
            "prompt_tokens": usage.prompt_tokens,
            "completion_tokens": usage.completion_tokens,
            "tokens_estimated": usage.estimated,
            "cost_usd": None if usage.cost_usd is None else round(usage.cost_usd, 6),
        }
