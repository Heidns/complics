"""Answer eval: the golden set through the full pipeline (real LLM), then metrics.

uv run python -m complics_api.evaluation answers [--fresh] [--judge]

Answers are cached per question in eval/results/answers-<provider-model>.json, because
Groq's free tier allows 100 requests a day; a rerun only asks for missing questions.
The judge (a second model) checks each (sentence, cited passage) pair and is cached too.
"""

from __future__ import annotations

import asyncio
import json
import os
import random
import re
import statistics
import time
import urllib.request
from pathlib import Path
from typing import Any

import yaml

from complics_api.evaluation.golden import Question, load_golden
from complics_api.evaluation.metrics import matches
from complics_api.evaluation.run import RESULTS
from complics_api.ingest.paths import ROOT

JUDGE_PAIRS = ROOT / "eval" / "judge" / "pairs.yaml"
TPM_BUDGET = 6000  # stay under Groq's 8,000 tokens a minute


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9.]+", "-", s).strip("-")


async def collect(fresh: bool) -> tuple[list[dict[str, Any]], Path]:
    from complics_api.main import build_state

    os.environ.setdefault("RATE_PER_MIN", "100000")
    state = build_state()
    providers = "+".join(f"{p.name}-{p.model}" for p in state.llm.providers)
    out = RESULTS / f"answers-{_slug(providers)}.json"
    cached: dict[str, Any] = {}
    if out.exists() and not fresh:
        cached = {r["id"]: r for r in json.loads(out.read_text(encoding="utf-8"))["answers"]}
    rows: list[dict[str, Any]] = []
    window: list[tuple[float, int]] = []
    for q in load_golden().questions:
        if q.id in cached and not cached[q.id]["done"].get("provider_error"):
            rows.append(cached[q.id])
            continue
        now = time.monotonic()
        window = [(t, n) for t, n in window if now - t < 60]
        while window and sum(n for _, n in window) > TPM_BUDGET:
            await asyncio.sleep(5)
            now = time.monotonic()
            window = [(t, n) for t, n in window if now - t < 60]
        row: dict[str, Any] = {"id": q.id, "category": q.category, "sentences": []}
        async for event in state.answerer.events(q.question):
            if event.kind == "sources":
                row["passages"] = [
                    {"number": p["number"], "chunk_id": p["chunk_id"]}
                    for p in event.data["passages"]
                ]
                row["top_rerank_score"] = event.data["top_rerank_score"]
            elif event.kind == "sentence":
                row["sentences"].append(event.data)
            else:
                row["done"] = event.data
        window.append(
            (time.monotonic(), row["done"]["prompt_tokens"] + row["done"]["completion_tokens"])
        )
        rows.append(row)
        d = row["done"]
        status = f"abstain {d['abstain_reason']}" if d["abstained"] else "answered"
        print(
            f"{q.id}: {status} ({d['total_ms']:.0f} ms, {d['provider']})",
            flush=True,
        )
        out.write_text(
            json.dumps({"providers": providers, "answers": rows}, indent=1), encoding="utf-8"
        )
    await state.llm.aclose()
    out.write_text(
        json.dumps({"providers": providers, "answers": rows}, indent=1), encoding="utf-8"
    )
    return rows, out


def _pct(values: list[float], p: float) -> float | None:
    if not values:
        return None
    values = sorted(values)
    return round(values[min(len(values) - 1, int(p * (len(values) - 1) + 0.5))], 1)


def score(
    rows: list[dict[str, Any]],
    golden: dict[str, Question],
    nodes_by_chunk: dict[str, list[str]],
    section_of: dict[str, str],
) -> dict[str, Any]:
    precision: list[float] = []
    recall: list[float] = []
    tp = fp = fn = tn = 0
    held = sent = 0
    first: list[float] = []
    total: list[float] = []
    tokens: list[int] = []
    costs: list[float] = []
    by_reason: dict[str, int] = {}
    false_premise_answered = 0
    for r in rows:
        q = golden[r["id"]]
        d = r["done"]
        oos = q.category == "out_of_scope"
        if d["abstained"]:
            by_reason[d["abstain_reason"]] = by_reason.get(d["abstain_reason"], 0) + 1
        tp += oos and d["abstained"]
        fp += (not oos) and d["abstained"]
        fn += oos and not d["abstained"]
        tn += (not oos) and not d["abstained"]
        held += d["sentences_held"]
        sent += d["sentences_sent"]
        if d.get("provider"):
            tokens.append(d["prompt_tokens"] + d["completion_tokens"])
            if d.get("cost_usd") is not None:
                costs.append(d["cost_usd"])
        if not d["abstained"]:
            total.append(d["total_ms"])
            if d["first_sentence_ms"] is not None:
                first.append(d["first_sentence_ms"])
            if q.category == "false_premise":
                false_premise_answered += 1
        if q.gold and not d["abstained"]:
            number_to_chunk = {p["number"]: p["chunk_id"] for p in r["passages"]}
            cited = [number_to_chunk[n] for n in d["citations"] if n in number_to_chunk]
            good = [
                c
                for c in cited
                if any(matches(g, section_of[c], nodes_by_chunk.get(c, [])) for g in q.gold)
            ]
            precision.append(len(good) / len(cited) if cited else 0.0)
            covered = [
                g
                for g in q.gold
                if any(matches(g, section_of[c], nodes_by_chunk.get(c, [])) for c in cited)
            ]
            recall.append(len(covered) / len(q.gold))
    answerable = [r for r in rows if golden[r["id"]].gold]
    return {
        "questions": len(rows),
        "citation_precision": round(statistics.fmean(precision), 3) if precision else None,
        "citation_recall": round(statistics.fmean(recall), 3) if recall else None,
        "answered_with_gold": len(precision),
        "answerable_questions": len(answerable),
        "abstention_precision": round(tp / (tp + fp), 3) if tp + fp else None,
        "abstention_recall": round(tp / (tp + fn), 3) if tp + fn else None,
        "abstention_confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "abstain_reasons": by_reason,
        "false_premise_answered": false_premise_answered,
        "held_back_sentence_rate": round(held / (held + sent), 3) if held + sent else 0.0,
        "first_sentence_ms_p50": _pct(first, 0.5),
        "first_sentence_ms_p95": _pct(first, 0.95),
        "total_ms_p50": _pct(total, 0.5),
        "total_ms_p95": _pct(total, 0.95),
        "tokens_per_llm_query": round(statistics.fmean(tokens)) if tokens else None,
        "cost_per_llm_query_usd": round(statistics.fmean(costs), 6) if costs else None,
        "cost_known_for": f"{len(costs)}/{len(tokens)} LLM calls",
    }


JUDGE_PROMPT = """You check citations. Answer with one word, YES or NO.
YES if the passage states, or directly implies, everything in the sentence.
NO if the sentence adds anything the passage does not say.

Passage:
{passage}

Sentence:
{sentence}"""


def judge_pair(sentence: str, passage: str) -> bool:
    key = os.environ["GEMINI_API_KEY"]
    body = {
        "model": os.environ.get("JUDGE_MODEL", "gemini-3.5-flash-lite"),
        "messages": [
            {"role": "user", "content": JUDGE_PROMPT.format(passage=passage, sentence=sentence)}
        ],
        "temperature": 0,
        "max_tokens": 5,
    }
    for attempt in range(5):
        req = urllib.request.Request(
            "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310
                text = json.loads(resp.read())["choices"][0]["message"]["content"] or ""
            return text.strip().upper().startswith("YES")
        except OSError:
            time.sleep(5 * (attempt + 1))
    msg = "judge failed after retries"
    raise RuntimeError(msg)


def run_judge(rows: list[dict[str, Any]], text_of: dict[str, str], out: Path) -> dict[str, Any]:
    cache_path = out.with_name(out.stem + "-judge.json")
    cache: dict[str, bool] = (
        json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    )
    pairs: list[dict[str, Any]] = []
    for r in rows:
        if r["done"]["abstained"]:
            continue
        number_to_chunk = {p["number"]: p["chunk_id"] for p in r["passages"]}
        for s in r["sentences"]:
            for n in s["citations"]:
                chunk = number_to_chunk.get(n)
                if chunk is None:
                    continue
                key = f"{r['id']}|{s['text']}|{chunk}"
                if key not in cache:
                    cache[key] = judge_pair(s["text"], text_of[chunk])
                    cache_path.write_text(json.dumps(cache, indent=1), encoding="utf-8")
                pairs.append(
                    {"id": r["id"], "sentence": s["text"], "chunk_id": chunk, "judge": cache[key]}
                )
    # A sentence is faithful when at least one of its cited passages supports it.
    by_sentence: dict[tuple[str, str], bool] = {}
    for p in pairs:
        k = (p["id"], p["sentence"])
        by_sentence[k] = by_sentence.get(k, False) or p["judge"]
    write_label_file(pairs, text_of)
    agreement = judge_agreement(cache)
    return {
        "pairs_judged": len(pairs),
        "sentences_judged": len(by_sentence),
        "faithful_sentence_rate": round(sum(by_sentence.values()) / len(by_sentence), 3)
        if by_sentence
        else None,
        "judge_human_agreement": agreement,
    }


def write_label_file(pairs: list[dict[str, Any]], text_of: dict[str, str]) -> None:
    """30 pairs for the owner to label by hand; existing labels are kept."""
    existing: dict[str, Any] = {}
    if JUDGE_PAIRS.exists():
        data: dict[str, Any] = yaml.safe_load(JUDGE_PAIRS.read_text(encoding="utf-8")) or {}
        old: list[dict[str, Any]] = data.get("pairs", [])
        existing = {p["key"]: p for p in old}
    if len(existing) >= 30:
        return
    rng = random.Random(2026)  # noqa: S311 (sampling, not security)
    sample = rng.sample(pairs, min(30, len(pairs)))
    out: list[dict[str, Any]] = []
    for p in sample:
        key = f"{p['id']}|{p['sentence']}|{p['chunk_id']}"
        out.append(
            existing.get(key)
            or {
                "key": key,
                "sentence": p["sentence"],
                "passage_id": p["chunk_id"],
                "passage": text_of[p["chunk_id"]],
                "human": None,
            }
        )
    JUDGE_PAIRS.parent.mkdir(parents=True, exist_ok=True)
    header = (
        "# Hand labels for the faithfulness judge. For each pair, read the passage and set\n"
        "# human: yes   if the passage states (or directly implies) everything in the sentence\n"
        "# human: no    if the sentence adds anything the passage does not say\n"
        "# The judge's own verdicts are kept elsewhere so they do not influence you.\n"
    )
    JUDGE_PAIRS.write_text(
        header + yaml.safe_dump({"pairs": out}, sort_keys=False, allow_unicode=True, width=100),
        encoding="utf-8",
    )


def judge_agreement(cache: dict[str, bool]) -> dict[str, Any]:
    if not JUDGE_PAIRS.exists():
        return {"labelled": 0}
    data: dict[str, Any] = yaml.safe_load(JUDGE_PAIRS.read_text(encoding="utf-8")) or {}
    all_pairs: list[dict[str, Any]] = data.get("pairs", [])
    labelled = [p for p in all_pairs if p.get("human") is not None]
    agree = [
        (str(p["human"]).lower() in {"yes", "true"}) == cache[p["key"]]
        for p in labelled
        if p["key"] in cache
    ]
    return {
        "labelled": len(labelled),
        "agreement": round(sum(agree) / len(agree), 3) if agree else None,
    }


def run(fresh: bool, judge: bool) -> dict[str, Any]:
    from complics_api.ingest.paths import BUILD
    from complics_api.retrieval.store import IndexStore

    rows, out = asyncio.run(collect(fresh))
    store = IndexStore(BUILD / "index.sqlite")
    golden = {q.id: q for q in load_golden().questions}
    section_of = {c.id: c.section_id for c in store.chunks}
    report: dict[str, Any] = {
        "answers_file": out.name,
        **score(rows, golden, store.nodes_by_chunk, section_of),
    }
    if judge:
        text_of = {c.id: f"{c.heading}\n{c.text}" for c in store.chunks}
        report["judge"] = run_judge(rows, text_of, out)
    path = out.with_name(out.stem + "-metrics.json")
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report
