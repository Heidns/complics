"""Query analyser, fusion and metrics."""

from complics_api.evaluation.metrics import auroc, first_hits, ndcg_at, recall_at, reciprocal_rank
from complics_api.retrieval.analyser import analyse
from complics_api.retrieval.channels import fts_query
from complics_api.retrieval.fusion import weighted_rrf


def test_analyser_finds_sections_rules_forms_and_schedules() -> None:
    a = analyse("What does section 164(2)(a) of the Companies Act say?")
    assert a.citations == ["CA2013:s164(2)(a)"]
    assert a.doc_filter == "CA2013"
    a = analyse("Duties under section 8 of the LLP Act")
    assert a.citations == ["LLP2008:s8"]
    assert a.doc_filter == "LLP2008"
    a = analyse("What does rule 14 require, and when is Form DIR-12 due?")
    assert a.citations == ["DIR-R2014:r14"]
    assert a.forms == ["DIR-12"]
    assert analyse("Explain Schedule VII").citations == ["CA2013:schVII"]
    assert analyse("Which form, DIR 3 KYC or MGT-7?").forms == ["DIR-3-KYC", "MGT-7"]
    assert analyse("When is LLP Form 11 filed?").forms == ["LLP-11"]
    assert analyse("Can a director resign?").citations == []


def test_fts_query_drops_stopwords_and_quotes_tokens() -> None:
    assert (
        fts_query("What is the quorum for a Board meeting?") == '"quorum" OR "Board" OR "meeting"'
    )
    assert fts_query("Form DIR-12") == '"Form" OR "DIR-12"'


def test_weighted_rrf() -> None:
    fused = weighted_rrf({"exact": ["a"], "bm25": ["b", "a"]}, {"exact": 3.0, "bm25": 1.0}, k=60)
    assert [d for d, _ in fused] == ["a", "b"]
    assert weighted_rrf({"bm25": ["x"]}, {"bm25": 0.0}) == []


def test_metrics_count_each_gold_once() -> None:
    ranked = [
        ("CA2013:s92", ["CA2013:s92", "CA2013:s92(1)"]),
        ("CA2013:s92", ["CA2013:s92(4)"]),
        ("CA2013:s137", ["CA2013:s137(1)"]),
    ]
    hits = first_hits(["CA2013:s92(4)", "CA2013:s137"], ranked)
    assert hits == {"CA2013:s92(4)": 2, "CA2013:s137": 3}
    assert recall_at(hits, 2, 2) == 0.5
    assert reciprocal_rank(hits) == 0.5
    assert 0 < ndcg_at(hits, 2, 10) < 1
    # A section-level gold matches any chunk of that section.
    assert first_hits(["CA2013:s92"], ranked) == {"CA2013:s92": 1}


def test_auroc() -> None:
    assert auroc([3.0, 2.0], [1.0]) == 1.0
    assert auroc([1.0], [1.0]) == 0.5
    assert auroc([], [1.0]) is None
