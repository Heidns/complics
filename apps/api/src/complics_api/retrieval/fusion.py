"""Weighted Reciprocal Rank Fusion."""

from __future__ import annotations

from collections.abc import Mapping, Sequence


def weighted_rrf(
    rankings: Mapping[str, Sequence[str]], weights: Mapping[str, float], k: int = 60
) -> list[tuple[str, float]]:
    """score(d) = sum over channels of weight / (k + rank). Ties keep first-seen order."""
    scores: dict[str, float] = {}
    for channel, ranked in rankings.items():
        w = weights.get(channel, 1.0)
        if w == 0:
            continue
        for rank, doc in enumerate(ranked, start=1):
            scores[doc] = scores.get(doc, 0.0) + w / (k + rank)
    return sorted(scores.items(), key=lambda kv: -kv[1])
