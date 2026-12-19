"""Build apps/web/public/example-answers.json: the landing page's stats and the answers to
the example questions, so the site works while the API is asleep (Render cold start).

Answers come from the committed answer-eval run (real LLM output, verified by the same
sentence gate); nothing is generated here. Run from apps/api:
    uv run python ../../scripts/build_example_answers.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from complics_api.evaluation.golden import load_golden
from complics_api.generation.answer import PASSAGE_CHARS
from complics_api.ingest.paths import BUILD, ROOT
from complics_api.retrieval.store import IndexStore

ANSWERS = ROOT / "eval" / "results" / "answers-groq-qwen-qwen3.8-27b-gemini-gemini-3.5-flash-lite.json"
OUT = ROOT / "apps" / "web" / "public" / "example-answers.json"
DONE_KEYS = (
    "abstained",
    "abstain_reason",
    "citations",
    "sentences_sent",
    "sentences_held",
    "first_sentence_ms",
    "total_ms",
    "provider",
    "model",
    "prompt_tokens",
    "completion_tokens",
)


def main() -> None:
    store = IndexStore(BUILD / "index.sqlite")
    examples: list[str] = json.loads((ROOT / "data" / "examples" / "questions.json").read_text(encoding="utf-8"))[
        "questions"
    ]
    by_text = {q.question: q.id for q in load_golden().questions}
    run: dict[str, Any] = json.loads(ANSWERS.read_text(encoding="utf-8"))
    rows = {r["id"]: r for r in run["answers"]}

    answers: list[dict[str, Any]] = []
    for question in examples:
        row = rows[by_text[question]]
        passages = []
        for p in row["passages"]:
            c = store.by_id[p["chunk_id"]]
            citation, url = store.node_meta.get(c.section_id, (c.heading.split(" > ")[-1], ""))
            text = c.text if len(c.text) <= PASSAGE_CHARS else c.text[:PASSAGE_CHARS] + " ..."
            passages.append(
                {
                    "number": p["number"],
                    "chunk_id": c.id,
                    "label": c.heading,
                    "text": text,
                    "citation": citation,
                    "source_url": url,
                }
            )
        answers.append(
            {
                "question": question,
                "sources": {"passages": passages, "top_rerank_score": row["top_rerank_score"], "dense": True},
                "sentences": row["sentences"],
                "done": {k: row["done"].get(k) for k in DONE_KEYS},
            }
        )

    docs = [
        {"doc_id": r[0], "title": r[1], "short_title": r[2], "law_as_of": r[3]}
        for r in store.con.execute("SELECT doc_id, title, short_title, law_as_of FROM documents")
    ]
    law_as_of = store.con.execute("SELECT value FROM meta WHERE key = 'law_as_of'").fetchone()[0]
    out = {
        "note": "Saved answers from the committed answer-eval run; regenerate with scripts/build_example_answers.py.",
        "source": f"eval/results/{ANSWERS.name}",
        "stats": {
            "documents": docs,
            "chunks": len(store.chunks),
            "citable_nodes": len(store.node_ids),
            "law_as_of": law_as_of,
        },
        "answers": answers,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(answers)} example answers -> {OUT}")


if __name__ == "__main__":
    main()
