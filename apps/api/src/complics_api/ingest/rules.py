"""Parse Rules from an English Gazette notification PDF (OCR text) into nodes.

The profile gives the page range of the English rule text and a list of OCR
corrections. Lines are filtered (running heads, page numbers, OCR noise), re-joined
into paragraphs at enumeration markers, split into rules at "N. Heading.--" lines, and
each rule goes through the same tree builder as the Acts.
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass
from pathlib import Path

from complics_api.ingest.acts import ActParse
from complics_api.ingest.manifest import SourceDoc
from complics_api.ingest.models import Node
from complics_api.ingest.profiles import Profile
from complics_api.ingest.tree import Para, TreeNode, build, walk

RUNNING_HEAD_RE = re.compile(r"GAZETTE OF INDIA|^\[?\s*PA[RK]T\b|^\d{1,3}\s*$", re.IGNORECASE)
MARKER_START_RE = re.compile(r"^[\(\[]\s*[0-9A-Za-z]{1,5}\s*[\)\]]")
MARKER_ONLY_RE = re.compile(r"^[\(\[]?\s*[0-9A-Za-z]{1,4}\s*[\)\]]\s*$")
PARA_START_RE = re.compile(r"^(?:[\(\[]\s*[0-9A-Za-z]{1,5}\s*[\)\]]|Provided\b|Explanation\b)")
RULE_HEAD_RE = re.compile(
    r"^(?P<num>\d{1,2}[A-Z]?)\.?\s+(?P<title>[A-Z][^\n]{2,200}?)\s*[.,]?\s*[-\u2014\u2013]+\s*(?P<rest>.*)$"
)
RULE_NUMBER_ONLY_RE = re.compile(r"^\d{1,2}[A-Z]?\.$")
GSR_RE = re.compile(r"G\.S\.R\.\s*\d+\s*\(E\)")
DATE_RE = re.compile(r"the (\d{1,2})(?:st|nd|rd|th) (\w+),? (\d{4})")
WORDISH_RE = re.compile(r"[A-Za-z]{2,}")


def is_noise(line: str) -> bool:
    """OCR debris: mostly symbols, or short runs that are not words."""
    if not line.strip():
        return True
    if RUNNING_HEAD_RE.search(line):
        return True
    if MARKER_ONLY_RE.match(line):
        return False
    letters = sum(ch.isalpha() for ch in line)
    symbols = sum(not (ch.isalnum() or ch.isspace() or ch in ".,;:()-'\"/") for ch in line)
    if symbols > max(2, len(line) * 0.15):
        return True
    words = WORDISH_RE.findall(line)
    return letters < 3 or (len(line) < 25 and not any(w.islower() for w in words))


@dataclass
class TextStats:
    pages: int
    lines: int
    dropped_lines: int
    ocr_fixes_applied: int


def extract_lines(pdf: Path, profile: Profile) -> tuple[list[str], TextStats]:
    import pymupdf  # ingest group only

    if profile.pages is None:
        msg = f"{profile.doc_id}: gazette_pdf profiles need a page range"
        raise ValueError(msg)
    start, end = profile.pages
    kept: list[str] = []
    total = dropped = fixes = 0
    with pymupdf.open(pdf) as document:
        for page_no in range(start, end + 1):
            page_text = str(document[page_no].get_text("text"))  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
            for raw in page_text.splitlines():
                line = " ".join(raw.split())
                total += 1
                # Fix first: several fixes restore a marker that would otherwise look
                # like noise ("1 a)" is clause (a)).
                for fix in profile.ocr_fixes:
                    line, n = re.subn(fix.pattern, fix.repl, line)
                    fixes += n
                if RULE_NUMBER_ONLY_RE.match(line):
                    kept.append(line)
                    continue
                if is_noise(line):
                    dropped += 1
                    continue
                kept.append(line)
    # A marker or rule number alone on a line ("(b)", "11.") belongs to the next line.
    fixed: list[str] = []
    for line in kept:
        if fixed and (MARKER_ONLY_RE.match(fixed[-1]) or RULE_NUMBER_ONLY_RE.match(fixed[-1])):
            fixed[-1] = f"{fixed[-1]} {line}"
        else:
            fixed.append(line)
    return fixed, TextStats(end - start + 1, total, dropped, fixes)


def to_paragraphs(lines: list[str]) -> list[str]:
    paras: list[str] = []
    for line in lines:
        if not paras or PARA_START_RE.match(line) or RULE_HEAD_RE.match(line):
            paras.append(line)
        else:
            paras[-1] = f"{paras[-1]} {line}"
    return paras


@dataclass
class RulesParse(ActParse):
    stats: TextStats | None = None
    rule_heads_found: int = 0


def parse_rules(doc: SourceDoc, profile: Profile, pdf: Path) -> RulesParse:
    lines, stats = extract_lines(pdf, profile)
    paras = to_paragraphs(lines)
    prefix = doc.doc_id
    status = f" ({doc.status})" if doc.status else ""

    preamble: list[str] = []
    rules: list[tuple[str, str, list[str]]] = []
    for para in paras:
        m = RULE_HEAD_RE.match(para)
        if m and (not rules or next_rule_ok(rules[-1][0], m.group("num"))):
            rest = m.group("rest").strip()
            rules.append((m.group("num"), m.group("title").strip(" .,"), [rest] if rest else []))
        elif rules:
            rules[-1][2].append(para)
        else:
            preamble.append(para)

    pre_text = " ".join(preamble)
    gsr = GSR_RE.search(pre_text)
    notified = DATE_RE.search(pre_text)
    nodes: list[Node] = []
    order = 0
    if preamble:
        nodes.append(
            Node(
                id=f"{prefix}:preamble",
                doc_id=prefix,
                kind="preamble",
                label=f"{doc.short_title}, notification",
                title=gsr.group(0) if gsr else None,
                text=pre_text,
                order=order,
                breadcrumb=f"{doc.short_title}{status}",
                source_url=doc.url,
            )
        )
        order += 1

    warnings: dict[str, list[str]] = {}
    gaps: dict[str, list[str]] = {}
    for number, title, body in rules:
        rid = f"{prefix}:r{number}"
        breadcrumb = f"{doc.short_title}{status} > Rule {number}: {title}"
        result = build([Para(text=p, indent=1) for p in body])
        if result.warnings:
            warnings[rid] = result.warnings
        if result.gaps:
            gaps[rid] = result.gaps
        nodes.append(
            Node(
                id=rid,
                doc_id=prefix,
                kind="rule",
                label=f"{doc.short_title}, Rule {number}",
                number=number,
                title=title,
                text="\n".join(result.root.texts),
                section_id=rid,
                order=order,
                breadcrumb=breadcrumb,
                source_url=doc.url,
            )
        )
        order += 1
        seen: set[str] = {rid}
        for tn in walk(result.root):
            node_id = f"{rid}{tn.cite}"
            if node_id in seen:
                warnings.setdefault(rid, []).append(f"duplicate id {node_id}")
                n = 2
                while f"{node_id}#{n}" in seen:
                    n += 1
                node_id = f"{node_id}#{n}"
            seen.add(node_id)
            nodes.append(
                Node(
                    id=node_id,
                    doc_id=prefix,
                    kind=tn.kind,
                    label=_rule_label(doc.short_title, number, tn),
                    number=tn.key.token if tn.key else None,
                    text="\n".join(tn.texts),
                    parent_id=rid
                    if tn.parent is None or tn.parent.kind == "section"
                    else f"{rid}{tn.parent.cite}",
                    section_id=rid,
                    order=order,
                    breadcrumb=breadcrumb,
                )
            )
            order += 1

    numbers = [r[0] for r in rules]
    rule_gaps: list[str] = []
    for prev, cur in itertools.pairwise(numbers):
        p, c = int(re.sub(r"\D", "", prev)), int(re.sub(r"\D", "", cur))
        rule_gaps.extend(str(n) for n in range(p + 1, c))
    from datetime import date

    from complics_api.ingest.acts import MONTHS

    notified_on = None
    if notified:
        month = MONTHS.get(notified.group(2).lower())
        if month:
            notified_on = date(int(notified.group(3)), month, int(notified.group(1)))
    return RulesParse(
        noted_omissions={},
        nodes=nodes,
        warnings=warnings,
        gaps=gaps,
        section_gaps=rule_gaps,
        omitted=[],
        missing_sections=[],
        law_as_of=notified_on,
        amendments_through=None,
        stats=stats,
        rule_heads_found=len(rules),
    )


def next_rule_ok(prev: str, cur: str) -> bool:
    """Rule numbers only go up; a "3." inside a form or a list is not a new rule."""
    p = int(re.sub(r"\D", "", prev))
    c = int(re.sub(r"\D", "", cur))
    return p < c <= p + 3 or (c == p and cur != prev)


def _rule_label(short_title: str, number: str, tn: TreeNode) -> str:
    cite = tn.cite
    if ":" in cite:
        base, extra = cite.split(":", 1)
        m = re.match(r"(proviso|expl)(\d+)", extra)
        word = "proviso" if m and m.group(1) == "proviso" else "Explanation"
        return f"{short_title}, Rule {number}{base}, {word} {m.group(2) if m else ''}".rstrip()
    return f"{short_title}, Rule {number}{cite}"
