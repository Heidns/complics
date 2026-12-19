"""Retrieval eval: run the golden set through each config and report the ablation table.

uv run python -m complics_api.evaluation retrieval [--embedder ...] [--offline]
uv run python -m complics_api.evaluation gate   # CI: fail if Recall@10 drops > 2 points

Query embeddings come from eval/cache/<embedder>.json; --offline (CI) never calls an
embedding API, so a question missing from the cache is an error.
"""

from __future__ import annotations

import json
import statistics
import time
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from typing import Any

from complics_api.evaluation.golden import Question, load_golden
from complics_api.evaluation.metrics import (
    auroc,
    first_hits,
    ndcg_at,
    recall_at,
    reciprocal_rank,
)
from complics_api.ingest.paths import BUILD, EMBEDDINGS, ROOT
from complics_api.retrieval.embed import Embedder, QueryCache, make_embedder, slug
from complics_api.retrieval.pipeline import RetrievalConfig, Retriever
from complics_api.retrieval.rerank import Reranker
from complics_api.retrieval.store import IndexStore

EVAL = ROOT / "eval"
RESULTS = EVAL / "results"
CACHE = EVAL / "cache"
BASELINE = EVAL / "baseline" / "retrieval.json"
GATE_DROP = 0.02
FINAL = "exact+bm25+dense+rerank"

CONFIGS = [
    RetrievalConfig("exact", {"exact": 1.0}, rerank=False),
    RetrievalConfig("bm25", {"bm25": 1.0}, rerank=False),
    RetrievalConfig("dense", {"dense": 1.0}, rerank=False),
    RetrievalConfig("bm25+dense", {"bm25": 1.0, "dense": 1.0}, rerank=False),
    RetrievalConfig("exact+bm25+dense", {"exact": 3.0, "bm25": 1.0, "dense": 1.0}, rerank=False),
    RetrievalConfig("bm25+dense+rerank", {"bm25": 1.0, "dense": 1.0}, rerank=True),
    # ADR 0003: what the API serves when no query embedding is available.
    RetrievalConfig("exact+bm25+rerank", {"exact": 3.0, "bm25": 1.0}, rerank=True),
    RetrievalConfig(
        "exact+bm25+dense+rerank@15",
        {"exact": 3.0, "bm25": 1.0, "dense": 1.0},
        rerank=True,
        rerank_top=15,
    ),
    RetrievalConfig(FINAL, {"exact": 3.0, "bm25": 1.0, "dense": 1.0}, rerank=True),
]


def evaluate(
    retriever: Retriever, questions: list[Question], config: RetrievalConfig, cache: QueryCache
) -> dict[str, Any]:
    per_q: list[dict[str, Any]] = []
    latencies: list[float] = []
    for q in questions:
        vector = cache.embed_query(q.question) if config.weights.get("dense") else None
        start = time.perf_counter()
        result = retriever.retrieve(q.question, config, vector)
        latencies.append((time.perf_counter() - start) * 1000)
        ranked = [
            (retriever.store.by_id[r.chunk_id].section_id, retriever.nodes_of(r.chunk_id))
            for r in result.results[:10]
        ]
        row: dict[str, Any] = {
            "id": q.id,
            "category": q.category,
            "top": [r.chunk_id for r in result.results[:5]],
            "top_rerank_score": result.top_rerank_score,
        }
        if q.gold:
            hits = first_hits(q.gold, ranked)
            n = len(q.gold)
            row |= {
                "recall@5": recall_at(hits, n, 5),
                "recall@10": recall_at(hits, n, 10),
                "mrr": reciprocal_rank(hits),
                "ndcg@10": ndcg_at(hits, n, 10),
                "hits": hits,
            }
        per_q.append(row)
    scored = [r for r in per_q if "recall@10" in r]

    def mean(key: str, rows: list[dict[str, Any]]) -> float:
        return round(statistics.fmean(r[key] for r in rows), 4) if rows else 0.0

    by_cat: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in scored:
        by_cat[r["category"]].append(r)
    summary: dict[str, Any] = {
        "config": asdict(config),
        "questions_scored": len(scored),
        "recall@5": mean("recall@5", scored),
        "recall@10": mean("recall@10", scored),
        "mrr": mean("mrr", scored),
        "ndcg@10": mean("ndcg@10", scored),
        "by_category": {
            c: {"n": len(rs), "recall@10": mean("recall@10", rs), "mrr": mean("mrr", rs)}
            for c, rs in sorted(by_cat.items())
        },
        "latency_ms_p50": round(statistics.median(latencies), 1),
        "latency_ms_p95": round(sorted(latencies)[int(0.95 * (len(latencies) - 1))], 1),
        "questions": per_q,
    }
    if config.rerank:
        answerable = [r["top_rerank_score"] for r in per_q if r["category"] != "out_of_scope"]
        oos = [r["top_rerank_score"] for r in per_q if r["category"] == "out_of_scope"]
        summary["abstention_auroc_top_rerank"] = auroc(answerable, oos)
    return summary


def load(embedder_spec: str | None, offline: bool) -> tuple[Retriever, QueryCache, str]:
    from complics_api.settings import load_env_file

    load_env_file()
    embedder: Embedder | None = None
    if offline:
        name = embedder_spec or "ollama:nomic-embed-text"
    else:
        embedder = make_embedder(embedder_spec)
        name = embedder.name
    store = IndexStore(BUILD / "index.sqlite", EMBEDDINGS / slug(name))
    cache = QueryCache(CACHE / f"{slug(name)}.json", name, embedder)
    return Retriever(store, Reranker()), cache, name


def run_retrieval(
    embedder_spec: str | None, offline: bool, only: str | None = None
) -> dict[str, Any]:
    retriever, cache, name = load(embedder_spec, offline)
    questions = load_golden().questions
    report: dict[str, Any] = {"embedder": name, "configs": {}}
    try:
        for config in CONFIGS:
            if only is None or config.name == only:
                report["configs"][config.name] = evaluate(retriever, questions, config, cache)
    finally:
        cache.save()
    if only is not None:
        return report
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"retrieval-{slug(name)}.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (RESULTS / f"ablation-{slug(name)}.md").write_text(table(report), encoding="utf-8")
    print(table(report))
    return report


def table(report: dict[str, Any]) -> str:
    lines = [
        f"Retrieval ablation, embedder `{report['embedder']}`, "
        f"{next(iter(report['configs'].values()))['questions_scored']} answerable questions\n",
        "| Config | Recall@5 | Recall@10 | MRR | nDCG@10 | p95 ms |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for name, s in report["configs"].items():
        lines.append(
            f"| {name} | {s['recall@5']:.3f} | {s['recall@10']:.3f} | {s['mrr']:.3f} | "
            f"{s['ndcg@10']:.3f} | {s['latency_ms_p95']:.0f} |"
        )
    final = report["configs"].get(FINAL)
    if final:
        lines += [
            "",
            f"By category ({FINAL}):",
            "",
            "| Category | n | Recall@10 | MRR |",
            "| --- | --- | --- | --- |",
        ]
        for c, s in final["by_category"].items():
            lines.append(f"| {c} | {s['n']} | {s['recall@10']:.3f} | {s['mrr']:.3f} |")
        if final.get("abstention_auroc_top_rerank") is not None:
            lines += [
                "",
                "Top rerank score separates answerable from out-of-scope questions "
                f"with AUROC {final['abstention_auroc_top_rerank']:.3f}.",
            ]
    return "\n".join(lines) + "\n"


def gate(embedder_spec: str | None) -> int:
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    report = run_retrieval(embedder_spec or baseline["embedder"], offline=True, only=FINAL)
    got = report["configs"][FINAL]["recall@10"]
    want = baseline["recall@10"]
    print(f"Recall@10 {got:.4f} (baseline {want:.4f}, allowed drop {GATE_DROP:.2f})")
    if got < want - GATE_DROP:
        print("FAIL: Recall@10 dropped more than 2 points")
        return 1
    return 0


def save_baseline(embedder_name: str, path: Path = BASELINE) -> None:
    """Record the final config's scores from a finished run as the CI baseline."""
    report = json.loads((RESULTS / f"retrieval-{slug(embedder_name)}.json").read_text("utf-8"))
    final = report["configs"][FINAL]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "embedder": report["embedder"],
                "config": FINAL,
                "recall@10": final["recall@10"],
                "mrr": final["mrr"],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
