"""Checks on the committed data: parse output, report, manifest, forms, and the index."""

import json
import sqlite3
from pathlib import Path

import pytest

from complics_api.ingest.forms import load_forms
from complics_api.ingest.index import build_index
from complics_api.ingest.manifest import load_manifest
from complics_api.ingest.models import Chunk, CrossRef, Node, Term
from complics_api.ingest.paths import BASELINE
from complics_api.ingest.pipeline import load_parsed

Parsed = tuple[list[Node], list[Chunk], list[CrossRef], list[Term]]


@pytest.fixture(scope="module")
def parsed() -> Parsed:
    return load_parsed()


def test_manifest_is_pinned() -> None:
    for doc in load_manifest().documents:
        assert doc.sha256 and len(doc.sha256) == 64, doc.doc_id
        assert doc.law_as_of, doc.doc_id


def test_report_matches_committed_jsonl(parsed: Parsed) -> None:
    nodes, chunks, _, _ = parsed
    report = json.loads(BASELINE.read_text(encoding="utf-8"))
    assert report["totals"]["nodes"] == len(nodes)
    assert report["totals"]["chunks"] == len(chunks)
    checks = report["exit_checks"]
    assert checks["no_unexplained_numbering_gaps"]
    assert checks["no_section_number_gaps"]
    assert checks["forms_resolve"]
    assert checks["section_text_fallback_under_2pct"]


def test_ids_are_unique(parsed: Parsed) -> None:
    nodes, chunks, _, _ = parsed
    assert len({n.id for n in nodes}) == len(nodes)
    assert len({c.id for c in chunks}) == len(chunks)


def test_forms_have_sources() -> None:
    for form in load_forms().forms:
        assert form.sources, form.form_id
        if form.timeline:
            assert form.timeline_source, form.form_id


def test_index_builds_and_answers(tmp_path: Path) -> None:
    path = build_index(tmp_path / "index.sqlite")
    con = sqlite3.connect(path)
    hits = con.execute(
        "SELECT c.section_id FROM chunks_fts JOIN chunks c ON c.rowid = chunks_fts.rowid "
        "WHERE chunks_fts MATCH ? ORDER BY bm25(chunks_fts) LIMIT 3",
        ("unsound mind insolvent director",),
    ).fetchall()
    assert ("CA2013:s164",) in hits
    exact = con.execute(
        "SELECT chunk_id FROM chunk_nodes WHERE node_id = ?", ("CA2013:s164(2)(a)",)
    ).fetchall()
    assert exact
    assert con.execute("SELECT value FROM meta WHERE key='law_as_of'").fetchone()[0]


def test_directors_rules_are_tagged_and_linked(parsed: Parsed) -> None:
    nodes, _, refs, _ = parsed
    by_id = {n.id: n for n in nodes}
    rules = [n for n in nodes if n.doc_id == "DIR-R2014" and n.kind == "rule"]
    assert [r.number for r in rules] == [str(i) for i in range(1, 19)]
    # Every Rules node says it is the 2014 text without later amendments.
    for n in nodes:
        if n.doc_id == "DIR-R2014" and n.kind != "preamble":
            assert "later amendments not applied" in n.breadcrumb, n.id
    assert "DIR-9" in by_id["DIR-R2014:r14(2)"].text
    # "section 164" inside the Rules points at the Companies Act.
    assert any(
        r.from_id.startswith("DIR-R2014:r14") and r.to_id.startswith("CA2013:s164") and r.resolved
        for r in refs
    )
    doc = next(d for d in load_manifest().documents if d.doc_id == "DIR-R2014")
    assert doc.amendments_not_applied, "amendment notifications are listed"
