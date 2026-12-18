"""Tune gate 1: the rerank-score threshold below which the API abstains without an LLM call.

Rule: the threshold sits a fixed margin below the lowest top-rerank score of any
answerable golden question, so on the golden set gate 1 never refuses an answerable
question; it only removes the clearly unrelated ones. Gates 2 and 3 catch the rest.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from complics_api.evaluation.run import FINAL, RESULTS
from complics_api.generation.answer import GATES_FILE
from complics_api.retrieval.embed import slug

MARGIN = 0.3


def tune(embedder_name: str, out: Path = GATES_FILE) -> dict[str, Any]:
    report = json.loads(
        (RESULTS / f"retrieval-{slug(embedder_name)}.json").read_text(encoding="utf-8")
    )
    rows = report["configs"][FINAL]["questions"]
    answerable = [r["top_rerank_score"] for r in rows if r["category"] != "out_of_scope"]
    oos = {r["id"]: r["top_rerank_score"] for r in rows if r["category"] == "out_of_scope"}
    threshold = round(min(answerable) - MARGIN, 2)
    caught = sorted(q for q, s in oos.items() if s < threshold)
    gates = {
        "rerank_threshold": threshold,
        "max_held_share": 0.5,
        "tuned_on": f"eval/results/retrieval-{slug(embedder_name)}.json ({FINAL})",
        "rule": f"lowest answerable top rerank score minus {MARGIN}",
        "lowest_answerable": round(min(answerable), 3),
        "out_of_scope_caught_by_gate1": caught,
        "out_of_scope_passed_to_llm": sorted(set(oos) - set(caught)),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(gates, indent=2) + "\n", encoding="utf-8")
    return gates
