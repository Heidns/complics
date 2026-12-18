"""Retrieval metrics over ranked chunks, with gold given as citation IDs.

A chunk matches a gold ID when it holds that node or a node under it. Each gold ID is
counted once, at the first chunk that matches it, so several chunks of one long section
do not inflate the scores.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence


def matches(gold: str, chunk_section: str, chunk_nodes: Iterable[str]) -> bool:
    if gold == chunk_section:
        return True
    return any(n == gold or n.startswith((f"{gold}(", f"{gold}:")) for n in chunk_nodes)


def first_hits(gold: Sequence[str], ranked: Sequence[tuple[str, Sequence[str]]]) -> dict[str, int]:
    """Gold ID -> 1-based rank of the first chunk that matches it."""
    hits: dict[str, int] = {}
    for rank, (section, nodes) in enumerate(ranked, start=1):
        for g in gold:
            if g not in hits and matches(g, section, nodes):
                hits[g] = rank
    return hits


def recall_at(hits: dict[str, int], n_gold: int, k: int) -> float:
    return sum(1 for r in hits.values() if r <= k) / n_gold


def reciprocal_rank(hits: dict[str, int]) -> float:
    return 1.0 / min(hits.values()) if hits else 0.0


def ndcg_at(hits: dict[str, int], n_gold: int, k: int) -> float:
    dcg = sum(1.0 / math.log2(r + 1) for r in hits.values() if r <= k)
    ideal = sum(1.0 / math.log2(i + 2) for i in range(min(n_gold, k)))
    return dcg / ideal if ideal else 0.0


def auroc(positives: Sequence[float], negatives: Sequence[float]) -> float | None:
    """Probability a random positive scores above a random negative (ties count half)."""
    if not positives or not negatives:
        return None
    wins = 0.0
    for p in positives:
        for n in negatives:
            wins += 1.0 if p > n else 0.5 if p == n else 0.0
    return wins / (len(positives) * len(negatives))
