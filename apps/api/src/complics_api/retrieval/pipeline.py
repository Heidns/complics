"""Retrieval pipeline: analyse -> exact + BM25 + dense -> weighted RRF -> rerank."""

from __future__ import annotations

from dataclasses import dataclass, field

from complics_api.retrieval import channels
from complics_api.retrieval.analyser import Analysis, analyse
from complics_api.retrieval.embed import Vector
from complics_api.retrieval.fusion import weighted_rrf
from complics_api.retrieval.rerank import Reranker
from complics_api.retrieval.store import IndexStore


@dataclass(frozen=True)
class RetrievalConfig:
    name: str
    weights: dict[str, float] = field(
        default_factory=lambda: {"exact": 3.0, "bm25": 1.0, "dense": 1.0}
    )
    rerank: bool = True
    rerank_top: int = 30
    # Exact hits skip the reranker's judgement: they stay on top, in the order cited.
    pin_exact: bool = True
    depth: int = 50


@dataclass
class Retrieved:
    chunk_id: str
    score: float


@dataclass
class RetrievalResult:
    analysis: Analysis
    results: list[Retrieved]
    channels: dict[str, list[str]]
    top_rerank_score: float | None = None


class Retriever:
    def __init__(self, store: IndexStore, reranker: Reranker | None = None) -> None:
        self.store = store
        self.reranker = reranker

    def retrieve(
        self, question: str, config: RetrievalConfig, query_vector: Vector | None
    ) -> RetrievalResult:
        analysis = analyse(question)
        ranked: dict[str, list[str]] = {}
        w = config.weights
        if w.get("exact", 0):
            ranked["exact"] = channels.exact(self.store, analysis)
        if w.get("bm25", 0):
            ranked["bm25"] = channels.bm25(self.store, question, analysis.doc_filter, config.depth)
        if w.get("dense", 0):
            if query_vector is None:
                msg = "dense channel needs a query vector"
                raise ValueError(msg)
            ranked["dense"] = channels.dense(
                self.store, query_vector, analysis.doc_filter, config.depth
            )
        fused = [Retrieved(cid, s) for cid, s in weighted_rrf(ranked, w)]
        top_score: float | None = None
        if config.rerank:
            if self.reranker is None:
                msg = "config asks for reranking but no reranker is loaded"
                raise ValueError(msg)
            head, tail = fused[: config.rerank_top], fused[config.rerank_top :]
            exact_hits: list[str] = ranked.get("exact") or []
            pinned = set(exact_hits[:5]) if config.pin_exact else set[str]()
            passages = [self._passage(r.chunk_id) for r in head]
            scores = self.reranker.score(question, passages)
            rescored = [Retrieved(r.chunk_id, s) for r, s in zip(head, scores, strict=True)]
            top_score = max(scores) if scores else None
            rescored.sort(key=lambda r: (r.chunk_id not in pinned, -r.score))
            fused = rescored + tail
        return RetrievalResult(analysis, fused, ranked, top_score)

    def nodes_of(self, chunk_id: str) -> list[str]:
        return self.store.nodes_by_chunk.get(chunk_id, [])

    def _passage(self, chunk_id: str) -> str:
        c = self.store.by_id[chunk_id]
        return f"{c.heading}\n{c.text}"
