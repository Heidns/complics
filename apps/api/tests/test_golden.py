"""The golden set: mix, gold IDs that exist, and evidence quoted from the gold text."""

import re
from collections import Counter

from complics_api.evaluation.golden import load_golden
from complics_api.ingest.pipeline import load_parsed

MIX = {
    "exact": 10,
    "conceptual": 15,
    "procedural": 8,
    "multi_section": 7,
    "out_of_scope": 7,
    "false_premise": 3,
}


def _norm(s: str) -> str:
    return re.sub(r"[\[\]\s]+", " ", s).strip().lower()


def test_golden_set_mix_and_ids() -> None:
    questions = load_golden().questions
    assert Counter(q.category for q in questions) == MIX
    assert len({q.id for q in questions}) == 50
    for q in questions:
        assert bool(q.gold) == (q.category != "out_of_scope"), q.id
        if any(g.startswith("DIR-R2014") for g in q.gold):
            assert q.rules_text and "not applied" in q.rules_text, q.id


def test_every_evidence_quote_is_in_the_gold_text() -> None:
    nodes, _, _, _ = load_parsed()
    by_id = {n.id: n for n in nodes}
    for q in load_golden().questions:
        if not q.gold:
            continue
        parts: list[str] = []
        for g in q.gold:
            assert g in by_id, f"{q.id}: {g} is not a node"
            parts += [
                n.text for i, n in by_id.items() if i == g or i.startswith((f"{g}(", f"{g}:"))
            ]
        text = _norm(" ".join(parts))
        for piece in q.label.evidence.split(" ... "):
            assert _norm(piece.strip('"')) in text, f"{q.id}: {piece[:60]}"
