"""The three retrieval channels. Each returns chunk IDs, best first."""

from __future__ import annotations

import re

import numpy as np
import numpy.typing as npt

from complics_api.retrieval.analyser import Analysis
from complics_api.retrieval.store import IndexStore

FTS_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
# Very common words in this corpus carry no signal; BM25 already down-weights them, but
# dropping them keeps OR queries small.
STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "is",
        "it",
        "its",
        "may",
        "must",
        "of",
        "on",
        "or",
        "shall",
        "should",
        "such",
        "that",
        "the",
        "their",
        "there",
        "this",
        "to",
        "under",
        "what",
        "when",
        "where",
        "which",
        "who",
        "whom",
        "will",
        "with",
        "within",
        "without",
    ]
)


def exact(store: IndexStore, analysis: Analysis) -> list[str]:
    """Chunks for each cited ID, falling back from the deepest node to its section."""
    out: list[str] = []
    for cite in analysis.citations:
        target = cite
        while target and not store.chunks_for(target):
            # CA2013:s164(2)(a) -> CA2013:s164(2) -> CA2013:s164
            cut = target.rfind("(")
            target = target[:cut] if cut > target.find(":") else ""
        out.extend(store.chunks_for(target) if target else [])
    for form in analysis.forms:
        out.extend(store.form_chunks.get(form, []))
    return list(dict.fromkeys(out))


def fts_query(question: str) -> str:
    tokens = [t for t in FTS_TOKEN_RE.findall(question) if t.lower() not in STOPWORDS]
    return " OR ".join(f'"{t}"' for t in dict.fromkeys(tokens))


def bm25(store: IndexStore, question: str, doc_filter: str | None, limit: int = 50) -> list[str]:
    query = fts_query(question)
    if not query:
        return []
    sql = (
        "SELECT c.id FROM chunks_fts JOIN chunks c ON c.rowid = chunks_fts.rowid "
        "WHERE chunks_fts MATCH ? {filt} ORDER BY bm25(chunks_fts, 2.0, 1.0) LIMIT ?"
    )
    if doc_filter:
        rows = store.con.execute(sql.format(filt="AND c.doc_id = ?"), (query, doc_filter, limit))
    else:
        rows = store.con.execute(sql.format(filt=""), (query, limit))
    return [r[0] for r in rows]


def dense(
    store: IndexStore,
    query_vector: npt.NDArray[np.float32],
    doc_filter: str | None,
    limit: int = 50,
) -> list[str]:
    if store.embeddings is None:
        msg = "dense channel needs embeddings; load them with IndexStore(..., embeddings_dir)"
        raise RuntimeError(msg)
    q = query_vector / max(float(np.linalg.norm(query_vector)), 1e-12)
    scores = store.embeddings @ q
    if doc_filter:
        mask = np.array([c.doc_id != doc_filter for c in store.chunks])
        scores = np.where(mask, -np.inf, scores)
    top = np.argsort(-scores, kind="stable")[:limit]
    return [store.chunks[int(i)].id for i in top if np.isfinite(scores[int(i)])]
