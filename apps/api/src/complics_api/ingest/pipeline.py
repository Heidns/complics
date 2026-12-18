"""Parse step: raw sources -> committed JSONL + parse report."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from complics_api.ingest.acts import ActParse, load_raw, parse_act
from complics_api.ingest.chunker import chunk_nodes
from complics_api.ingest.fetch import pdf_path, raw_path, raw_text_path
from complics_api.ingest.forms import load_forms
from complics_api.ingest.manifest import SourceDoc, load_manifest, save_manifest
from complics_api.ingest.models import Chunk, CrossRef, Node, Term
from complics_api.ingest.paths import BASELINE
from complics_api.ingest.profiles import Profile, load_profile
from complics_api.ingest.rules import RulesParse, parse_rules
from complics_api.ingest.store import parsed_path, read_jsonl, write_jsonl
from complics_api.ingest.xref import extract_refs, extract_terms

FALLBACK_LIMIT = 0.02


def parse_all() -> dict[str, Any]:
    manifest = load_manifest()
    forms = load_forms()
    form_ids = {f.form_id for f in forms.forms}
    report: dict[str, Any] = {"documents": {}, "sources": {}}
    all_nodes: list[Node] = []

    previous: dict[str, Any] = (
        json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.exists() else {}
    )
    parses: list[tuple[SourceDoc, Profile, ActParse]] = []
    kept_ids: set[str] = set()
    for doc in manifest.documents:
        profile = load_profile(doc.doc_id)
        if profile.format == "gazette_pdf" and not pdf_path(doc).exists():
            # The owner-supplied PDF is not on this machine (CI): keep the committed
            # parse output and report entry for this document unchanged.
            print(f"{doc.doc_id}: no source PDF here; keeping committed parse output")
            nodes = read_jsonl(parsed_path(doc.doc_id, "nodes"), Node)
            all_nodes.extend(nodes)
            kept_ids |= {n.id for n in nodes}
            report["sources"][doc.doc_id] = doc.sha256
            report["documents"][doc.doc_id] = previous["documents"][doc.doc_id]
            continue
        if profile.format == "gazette_pdf":
            parsed: ActParse = parse_rules(doc, profile, pdf_path(doc))
        else:
            payload, text = load_raw(str(raw_path(doc)), str(raw_text_path(doc)))
            parsed = parse_act(doc, profile, payload, text)
        parses.append((doc, profile, parsed))
    known_ids = kept_ids | {n.id for _, _, p in parses for n in p.nodes}

    for doc, profile, parsed in parses:
        excluded = {f"{doc.doc_id}:sch{e.number}": e.reason for e in profile.excluded_schedules}
        chunks = [
            c
            for c in chunk_nodes(parsed.nodes, profile.chunk_max_chars)
            if c.section_id not in excluded
        ]
        refs = extract_refs(parsed.nodes, form_ids, known_ids, profile.parent_act)
        terms = extract_terms(parsed.nodes)
        write_jsonl(parsed_path(doc.doc_id, "nodes"), parsed.nodes)
        write_jsonl(parsed_path(doc.doc_id, "chunks"), chunks)
        write_jsonl(parsed_path(doc.doc_id, "refs"), refs)
        write_jsonl(parsed_path(doc.doc_id, "terms"), terms)
        all_nodes.extend(parsed.nodes)

        doc.amendments_through = (
            parsed.amendments_through.isoformat() if parsed.amendments_through else None
        )
        doc.law_as_of = parsed.law_as_of.isoformat() if parsed.law_as_of else None

        known = {g.where for g in profile.known_gaps}
        gap_lines = [f"{sec} {g}" for sec, gs in parsed.gaps.items() for g in gs]
        report["sources"][doc.doc_id] = doc.sha256
        report["documents"][doc.doc_id] = {
            "law_as_of": doc.law_as_of,
            "amendments_through": doc.amendments_through,
            "sections": sum(1 for n in parsed.nodes if n.kind in {"section", "rule"}),
            "sections_omitted": parsed.omitted,
            "sections_missing_from_source": parsed.missing_sections,
            "section_number_gaps": parsed.section_gaps,
            "nodes_by_kind": dict(sorted(Counter(n.kind for n in parsed.nodes).items())),
            "chunks": len(chunks),
            "chunks_by_kind": dict(sorted(Counter(c.kind for c in chunks).items())),
            "schedules_excluded_from_index": [
                {"id": sid, "reason": reason} for sid, reason in sorted(excluded.items())
            ],
            "section_chunks": sum(1 for c in chunks if c.kind != "schedule"),
            "section_fallback_chunks": sum(
                1 for c in chunks if c.kind != "schedule" and c.fallback
            ),
            "fallback_chunks": sum(1 for c in chunks if c.fallback),
            "chars": sum(len(c.text) for c in chunks),
            "fallback_chars": sum(len(c.text) for c in chunks if c.fallback),
            "numbering_gaps_explained_by_footnotes": sum(parsed.noted_omissions.values()),
            "numbering_gaps_known": sorted(g for g in gap_lines if g in known),
            "numbering_gaps_unexplained": sorted(g for g in gap_lines if g not in known),
            "warnings": {k: v for k, v in sorted(parsed.warnings.items())},
            "refs": {
                "total": len(refs),
                "resolved": sum(1 for r in refs if r.resolved),
                "unresolved_section_refs": sum(
                    1 for r in refs if not r.resolved and r.kind == "section"
                ),
                "form_refs": sum(1 for r in refs if r.kind == "form"),
            },
            "defined_terms": len(terms),
        }
        if isinstance(parsed, RulesParse) and parsed.stats is not None:
            report["documents"][doc.doc_id]["source_text"] = {
                "format": "OCR text of a Gazette PDF",
                "status": doc.status,
                "pages_parsed": parsed.stats.pages,
                "lines": parsed.stats.lines,
                "lines_dropped_as_noise": parsed.stats.dropped_lines,
                "ocr_fixes_applied": parsed.stats.ocr_fixes_applied,
                "rules_found": parsed.rule_heads_found,
                "amendments_not_applied": len(doc.amendments_not_applied or []),
            }

    save_manifest(manifest)
    node_ids = {n.id for n in all_nodes}
    report["forms"] = {
        "count": len(forms.forms),
        "unresolved_governing": sorted(
            f"{f.form_id} -> {g}" for f in forms.forms for g in f.governing if g not in node_ids
        ),
    }
    report["totals"] = totals(report)
    report["exit_checks"] = exit_checks(report)
    return report


def totals(report: dict[str, Any]) -> dict[str, Any]:
    docs = report["documents"].values()
    chunks = sum(d["chunks"] for d in docs)
    fallback = sum(d["fallback_chunks"] for d in docs)
    return {
        "chunks": chunks,
        "fallback_chunks": fallback,
        "fallback_share": round(fallback / chunks, 4) if chunks else 0.0,
        "section_chunks": sum(d["section_chunks"] for d in docs),
        "section_fallback_share": round(
            sum(d["section_fallback_chunks"] for d in docs)
            / max(1, sum(d["section_chunks"] for d in docs)),
            4,
        ),
        "fallback_char_share": round(
            sum(d["fallback_chars"] for d in docs) / max(1, sum(d["chars"] for d in docs)), 4
        ),
        "nodes": sum(sum(d["nodes_by_kind"].values()) for d in docs),
        "warnings": sum(sum(len(w) for w in d["warnings"].values()) for d in docs),
    }


def exit_checks(report: dict[str, Any]) -> dict[str, bool]:
    docs = report["documents"].values()
    return {
        "no_unexplained_numbering_gaps": all(not d["numbering_gaps_unexplained"] for d in docs),
        "no_section_number_gaps": all(not d["section_number_gaps"] for d in docs),
        "no_sections_missing_from_source": all(not d["sections_missing_from_source"] for d in docs),
        # Owner decision (2026-12-18): the check covers section text only. Schedules have
        # no statute numbering; they are indexed as flagged fallback chunks, and the
        # format-only ones are left out (see excluded_schedules in the profiles).
        "section_text_fallback_under_2pct": (
            report["totals"]["section_fallback_share"] < FALLBACK_LIMIT
        ),
        "forms_resolve": not report["forms"]["unresolved_governing"],
    }


def write_report(report: dict[str, Any]) -> None:
    BASELINE.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_parsed() -> tuple[list[Node], list[Chunk], list[CrossRef], list[Term]]:
    manifest = load_manifest()
    nodes: list[Node] = []
    chunks: list[Chunk] = []
    refs: list[CrossRef] = []
    terms: list[Term] = []
    for doc in manifest.documents:
        nodes += read_jsonl(parsed_path(doc.doc_id, "nodes"), Node)
        chunks += read_jsonl(parsed_path(doc.doc_id, "chunks"), Chunk)
        refs += read_jsonl(parsed_path(doc.doc_id, "refs"), CrossRef)
        terms += read_jsonl(parsed_path(doc.doc_id, "terms"), Term)
    return nodes, chunks, refs, terms
