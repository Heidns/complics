"""Cross-references and defined terms.

References like "sub-section (3) of section 152" or "Form DIR-12" become rows in a
reference table, so retrieval can pull in the sections a passage depends on. References
to other Acts ("section 5 of the Banking Regulation Act") are skipped.
"""

from __future__ import annotations

import re

from complics_api.ingest.models import CrossRef, Node, Term

SECTION_REF_RE = re.compile(
    r"\b(?:(?:sub-?section|clause|sub-clause)\s*\((?P<a>\w+)\)\s*of\s+)?"
    r"(?:(?:sub-?section|clause)\s*\((?P<b>\w+)\)\s*of\s+)?"
    r"section\s+(?P<sec>\d+[A-Z]{0,3})(?P<tail>(?:\s*\(\w+\))*)",
    re.IGNORECASE,
)
EXTERNAL_RE = re.compile(
    r"^[\s,]*(?:\(\w+\)\s*)*of\s+the\s+(?!said\b)(?!this\b)[A-Z][^;:.]{0,120}?Act\b"
)
FORM_RE = re.compile(r"\bForm\s+(?:No\.\s*)?(?P<form>[A-Z]{2,6}-?\s?\d{1,2}[A-Z]?(?:\s?KYC)?)\b")
TERM_RE = re.compile(
    r'^\[?\s*\(\w+\)\s*"(?P<t1>[^"]{2,80})"(?:\s*(?:,|or)\s*"(?P<t2>[^"]{2,80})")?'
)


def normalise_form(raw: str) -> str:
    form = re.sub(r"\s+", "", raw.upper())
    form = re.sub(r"^([A-Z]+)(\d)", r"\1-\2", form)
    return form.replace("KYC", "-KYC").replace("--", "-")


RULE_REF_RE = re.compile(
    r"\b(?:sub-rule\s*\((?P<sub>\w+)\)\s*of\s+)?rule\s+(?P<rule>\d+[A-Z]?)(?P<tail>(?:\s*\(\w+\))*)"
)


def extract_refs(
    nodes: list[Node],
    form_ids: set[str],
    known_ids: set[str] | None = None,
    parent_act: str | None = None,
) -> list[CrossRef]:
    """References from `nodes`. For Rules, "section N" points into `parent_act`."""
    by_id: set[str] = set(known_ids) if known_ids else set()
    by_id |= {n.id for n in nodes}
    refs: list[CrossRef] = []
    seen: set[tuple[str, str]] = set()
    for node in nodes:
        if node.kind in {"chapter", "schedule"} or not node.text:
            continue
        for m in SECTION_REF_RE.finditer(node.text):
            if EXTERNAL_RE.match(node.text[m.end() : m.end() + 160]):
                continue
            # Outer-to-inner: section, then sub-section, then clause.
            parts = [p for p in (m.group("b"), m.group("a")) if p]
            tail = re.findall(r"\((\w+)\)", m.group("tail") or "")
            act = parent_act or node.doc_id
            target = f"{act}:s{m.group('sec')}"
            best = target if target in by_id else None
            for part in [*tail, *parts]:
                candidate = f"{target}({part})"
                if candidate in by_id:
                    target = candidate
                    best = candidate
                else:
                    break
            to_id = best or f"{act}:s{m.group('sec')}"
            if to_id == node.section_id or (to_id, node.id) in seen:
                continue
            seen.add((to_id, node.id))
            refs.append(
                CrossRef(
                    from_id=node.id,
                    to_id=to_id,
                    kind="section",
                    raw=m.group(0)[:120],
                    resolved=best is not None,
                )
            )
        if parent_act:
            for m in RULE_REF_RE.finditer(node.text):
                target = f"{node.doc_id}:r{m.group('rule')}"
                parts = [*re.findall(r"\((\w+)\)", m.group("tail") or "")]
                if m.group("sub"):
                    parts.insert(0, m.group("sub"))
                best = target if target in by_id else None
                for part in parts:
                    if f"{target}({part})" in by_id:
                        target = f"{target}({part})"
                        best = target
                    else:
                        break
                to_id = best or f"{node.doc_id}:r{m.group('rule')}"
                if to_id == node.section_id or (to_id, node.id) in seen:
                    continue
                seen.add((to_id, node.id))
                refs.append(
                    CrossRef(
                        from_id=node.id,
                        to_id=to_id,
                        kind="rule",
                        raw=m.group(0)[:120],
                        resolved=best is not None,
                    )
                )
        for m in FORM_RE.finditer(node.text):
            form = normalise_form(m.group("form"))
            key = (f"FORM:{form}", node.id)
            if key in seen:
                continue
            seen.add(key)
            refs.append(
                CrossRef(
                    from_id=node.id,
                    to_id=f"FORM:{form}",
                    kind="form",
                    raw=m.group(0),
                    resolved=form in form_ids,
                )
            )
    return refs


def extract_terms(nodes: list[Node]) -> list[Term]:
    """Defined terms from each Act's definitions section (section 2)."""
    terms: list[Term] = []
    for node in nodes:
        if node.section_id is None or not node.section_id.endswith(":s2"):
            continue
        if node.kind not in {"subsection", "clause"}:
            continue
        m = TERM_RE.match(node.text)
        if not m:
            continue
        for group in ("t1", "t2"):
            term = m.group(group)
            if term:
                terms.append(Term(term=term.strip().lower(), node_id=node.id))
    return terms
