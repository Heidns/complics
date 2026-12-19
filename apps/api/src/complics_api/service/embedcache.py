"""Query-embedding cache (ADR 0003).

Questions are normalised (case, whitespace, punctuation) before lookup. Hits come from
an in-memory LRU and from a seed file of precomputed embeddings (the example
questions), so repeats never use the free tier's 1,000-a-day quota.
"""

from __future__ import annotations

import json
import re
from collections import OrderedDict
from pathlib import Path

import numpy as np
import structlog
from starlette.concurrency import run_in_threadpool

from complics_api.retrieval.embed import Embedder, QueryCache, Vector

log = structlog.get_logger()


class EmbeddingUnavailableError(RuntimeError):
    """The embedding API refused (daily quota spent) and the policy is to say so."""


def normalise(question: str) -> str:
    q = re.sub(r"[^\w\s()-]", " ", question.lower())
    return " ".join(q.split())


class EmbeddingCache:
    def __init__(
        self,
        embedder: Embedder | None,
        seed_files: list[Path],
        query_cache_files: list[Path] | None = None,
        max_size: int = 2000,
        on_unavailable: str = "busy",
    ) -> None:
        # ADR 0003: "busy" tells the user to come back later; "bm25" answers from the
        # exact and BM25 channels only (measured: Recall@10 0.965 vs 1.000 with dense).
        self.on_unavailable = on_unavailable
        self.embedder = embedder
        self.max_size = max_size
        self.lru: OrderedDict[str, Vector] = OrderedDict()
        self.seed: dict[str, Vector] = {}
        self.hits = self.misses = self.quota_hits = 0
        # eval/cache files are keyed by a hash of the exact question text.
        self.hashed: dict[str, Vector] = {}
        for path in query_cache_files or []:
            if path.exists():
                for k, vec in json.loads(path.read_text(encoding="utf-8")).items():
                    self.hashed[k] = np.asarray(vec, dtype=np.float32)
        for path in seed_files:
            if path.exists():
                for text, vec in json.loads(path.read_text(encoding="utf-8")).items():
                    self.seed[normalise(text)] = np.asarray(vec, dtype=np.float32)

    def cached(self, question: str) -> bool:
        key = normalise(question)
        return QueryCache.key(question) in self.hashed or key in self.seed or key in self.lru

    async def embed(self, question: str) -> Vector | None:
        """None when no embedding is available (quota spent, provider down)."""
        key = normalise(question)
        hashed = self.hashed.get(QueryCache.key(question))
        if hashed is not None:
            self.hits += 1
            return hashed
        if key in self.seed:
            self.hits += 1
            return self.seed[key]
        if key in self.lru:
            self.hits += 1
            self.lru.move_to_end(key)
            return self.lru[key]
        if self.embedder is None:
            return None
        self.misses += 1
        try:
            vec = await run_in_threadpool(self.embedder.embed_query, question)
        except Exception as err:  # quota or network: degrade, do not fail the request
            self.quota_hits += 1
            log.warning("embedding_unavailable", error=type(err).__name__, detail=str(err)[:200])
            if self.on_unavailable == "busy":
                raise EmbeddingUnavailableError(str(err)) from err
            return None
        self.lru[key] = vec
        if len(self.lru) > self.max_size:
            self.lru.popitem(last=False)
        return vec


def seed_from_query_cache(cache: QueryCache, questions: list[str], out: Path) -> None:
    """Write a seed file (question -> vector) for questions in a QueryCache."""
    data = {q: [float(x) for x in cache.embed_query(q)] for q in questions}
    out.write_text(json.dumps(data), encoding="utf-8")
