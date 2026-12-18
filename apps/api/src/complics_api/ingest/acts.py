"""Parse an Act fetched from India Code into nodes.

Sources (both from India Code, see data/manifest.yaml):
- `indiacode.json`: one record per section, body as HTML, plus amendment footnotes.
- `act.txt`: the full text of the official PDF. Used for the "As on" date, the
  chapter headings (from the Arrangement of Sections) and the Schedules, which the
  section API does not carry.
"""

from __future__ import annotations

import html
import itertools
import json
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from complics_api.ingest.manifest import SourceDoc
from complics_api.ingest.models import Node
from complics_api.ingest.profiles import Profile
from complics_api.ingest.tree import Para, TreeNode, build, walk

PARA_SPLIT_RE = re.compile(r"<br\s*/?>\s*(?:<hr[^>]*/?>)?", re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")
SUP_RE = re.compile(r"<sup>\s*\d+\s*</sup>", re.IGNORECASE)
WEF_RE = re.compile(r"w\.\s*e\.\s*f\.\s*(\d{1,2})\s*-\s*(\d{1,2})\s*-\s*(\d{4})")
AS_ON_RE = re.compile(r"\[As on the (\d{1,2})(?:st|nd|rd|th)? (\w+),? (\d{4})\]")
CHAPTER_RE = re.compile(r"^CHAPTER\s*([IVXL]+[A-Z]?)\s*$")
ARR_SECTION_RE = re.compile(r"^(\d+[A-Z]{0,3})\.\s+(.*)$")
OMITTED_RE = re.compile(r"^\[?\s*(omitted|repealed)\b", re.IGNORECASE)
MONTHS = {
    m: i
    for i, m in enumerate(
        [
            "january",
            "february",
            "march",
            "april",
            "may",
            "june",
            "july",
            "august",
            "september",
            "october",
            "november",
            "december",
        ],
        start=1,
    )
}


def clean_text(fragment: str) -> str:
    text = SUP_RE.sub("", fragment)
    text = TAG_RE.sub("", text)
    text = html.unescape(text).replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


# "[10A. Commencement of business, etc.-- (1) A company ..." : inserted sections repeat
# their number and title before the body.
INLINE_HEADING_RE = re.compile(r"^\[?\s*\d+[A-Z]*(?:-[A-Z])?\.\s?[A-Z].{0,250}?(?:--|\u2014)\s*")
# "...under section 408; [(91) "turnover" means ..." : a marker run into the previous
# paragraph. Only split before numbered markers after ";" or ":", which is unambiguous.
WRAPPED_REF_RE = re.compile(r"\b(?:sub-?section|section|clause|sub-clause|rule|item)\s*$", re.I)
RUN_IN_RE = re.compile(r"(?<=[;:])\s+(?=\[?\(\d+[A-Z]?\)\s)")


def html_to_paras(body: str) -> list[Para]:
    paras: list[Para] = []
    for raw in PARA_SPLIT_RE.split(body):
        indent = raw.count("margin-left")
        text = clean_text(raw)
        if not text:
            continue
        if not paras:
            stripped = INLINE_HEADING_RE.sub("", text, count=1)
            if stripped != text and stripped:
                text = ("[" if text.startswith("[") else "") + stripped
        for piece in RUN_IN_RE.split(text):
            piece = piece.strip()
            if not piece:
                continue
            if paras and WRAPPED_REF_RE.search(paras[-1].text):
                # "... sub-section" + "(2), the company shall ..." is one sentence that the
                # source broke in two; the "(2)" is a reference, not a new sub-section.
                paras[-1] = Para(text=f"{paras[-1].text} {piece}", indent=paras[-1].indent)
                continue
            paras.append(Para(text=piece, indent=indent))
    return paras


def parse_footnotes(raw: str) -> list[str]:
    notes = [clean_text(part) for part in PARA_SPLIT_RE.split(raw)]
    return [n for n in notes if n]


def wef_dates(footnotes: list[str]) -> list[date]:
    out: list[date] = []
    for note in footnotes:
        for d, m, y in WEF_RE.findall(note):
            if not 1950 <= int(y) <= 2100:
                continue  # typos in the source, e.g. "26-5-5017"
            try:
                out.append(date(int(y), int(m), int(d)))
            except ValueError:
                continue
    return out


def as_on_date(text: str) -> date | None:
    m = AS_ON_RE.search(text[:5000])
    if not m:
        return None
    month = MONTHS.get(m.group(2).lower())
    if month is None:
        return None
    return date(int(m.group(3)), month, int(m.group(1)))


@dataclass
class Arrangement:
    """What the Arrangement of Sections says: chapter of each section, and omissions."""

    chapter_of: dict[str, str] = field(default_factory=dict[str, str])
    chapter_titles: dict[str, str] = field(default_factory=dict[str, str])
    sections: list[str] = field(default_factory=list[str])
    omitted: set[str] = field(default_factory=set[str])
    body_start_line: int = 0


def parse_arrangement(text: str) -> Arrangement:
    lines = [ln.strip() for ln in text.splitlines()]
    arr = Arrangement()
    starts = [i for i, ln in enumerate(lines) if CHAPTER_RE.match(ln.replace(" ", " "))]
    if not starts:
        return arr
    # The body restarts at the second "CHAPTER I".
    body_start = next(
        (i for i in starts[1:] if CHAPTER_RE.match(lines[i]) and _chapter_no(lines[i]) == "I"),
        len(lines),
    )
    arr.body_start_line = body_start
    chapter: str | None = None
    expect_title = False
    for ln in lines[starts[0] : body_start]:
        if not ln:
            continue
        cm = CHAPTER_RE.match(ln)
        if cm:
            chapter = cm.group(1)
            expect_title = True
            continue
        if expect_title:
            if chapter is not None:
                arr.chapter_titles[chapter] = title_case(ln) if ln.isupper() else ln
            expect_title = False
            continue
        sm = ARR_SECTION_RE.match(ln)
        if sm and chapter is not None:
            number, title = sm.group(1), sm.group(2)
            if number in arr.chapter_of:
                continue  # a duplicate (e.g. the Schedule list); keep the first
            arr.chapter_of[number] = chapter
            arr.sections.append(number)
            if OMITTED_RE.match(title):
                arr.omitted.add(number)
    return arr


SMALL_WORDS = {
    "a",
    "an",
    "and",
    "as",
    "at",
    "by",
    "for",
    "in",
    "of",
    "on",
    "or",
    "the",
    "to",
    "with",
}


def title_case(text: str) -> str:
    words = text.lower().split()
    out = [w if i and w in SMALL_WORDS else w[:1].upper() + w[1:] for i, w in enumerate(words)]
    return " ".join(out)


def _chapter_no(line: str) -> str | None:
    m = CHAPTER_RE.match(line)
    return m.group(1) if m else None


SCHEDULE_HEAD_RE = re.compile(
    r"^(?:THE\s+)?(?:(FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH)\s+SCHEDULE|SCHEDULE\s+([IVX]+))\s*$"
)
ORDINAL_ROMAN = {
    "FIRST": "I",
    "SECOND": "II",
    "THIRD": "III",
    "FOURTH": "IV",
    "FIFTH": "V",
    "SIXTH": "VI",
    "SEVENTH": "VII",
    "EIGHTH": "VIII",
}
PAGE_NO_RE = re.compile(r"^\d{1,4}$")


def parse_schedules(text: str, body_start_line: int) -> list[tuple[str, str]]:
    """Return [(roman number, text)] for each Schedule in the body of the Act."""
    lines = [ln.strip() for ln in text.splitlines()]
    heads: list[tuple[int, str]] = []
    for i in range(body_start_line, len(lines)):
        m = SCHEDULE_HEAD_RE.match(lines[i])
        if m:
            heads.append((i, ORDINAL_ROMAN[m.group(1)] if m.group(1) else m.group(2)))
    # Keep the last run of headings in order (the body), dropping in-text mentions.
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for idx, (line_no, number) in enumerate(heads):
        if number in seen:
            continue
        end = heads[idx + 1][0] if idx + 1 < len(heads) else len(lines)
        body = [ln for ln in lines[line_no + 1 : end] if ln and not PAGE_NO_RE.match(ln)]
        if not body:
            continue
        seen.add(number)
        out.append((number, "\n".join(body)))
    return out


@dataclass
class ActParse:
    noted_omissions: dict[str, int]
    nodes: list[Node]
    warnings: dict[str, list[str]]
    gaps: dict[str, list[str]]
    section_gaps: list[str]
    omitted: list[str]
    missing_sections: list[str]
    law_as_of: date | None
    amendments_through: date | None


def _section_sort_key(number: str) -> tuple[int, str]:
    # 378Z-I style numbers exist (Chapter XXIA), hence the optional "-X" tail.
    m = re.match(r"^(\d+)([A-Z]*(?:-[A-Z])?)$", number)
    return (int(m.group(1)), m.group(2)) if m else (10**6, number)


def parse_act(doc: SourceDoc, profile: Profile, payload: dict[str, Any], text: str) -> ActParse:
    arr = parse_arrangement(text)
    law_as_of = as_on_date(text)
    nodes: list[Node] = []
    warnings: dict[str, list[str]] = {}
    gaps: dict[str, list[str]] = {}
    all_wef: list[date] = []
    order = 0
    prefix = doc.doc_id

    chapters_done: set[str] = set()
    noted_omissions: dict[str, int] = {}
    for record in payload["sections"]:
        meta: dict[str, str] = record["metadata"]
        number = meta.get("dc.identifier.section_number", "").strip()
        if not number:
            continue
        title = clean_text(meta.get("dc.title", ""))
        body = meta.get("dc.identifier.section_page_note", "")
        footnotes = parse_footnotes(meta.get("dc.identifier.section_footnote", ""))
        all_wef.extend(wef_dates(footnotes))
        chapter = arr.chapter_of.get(number)
        if chapter and chapter not in chapters_done:
            chapters_done.add(chapter)
            ch_title = arr.chapter_titles.get(chapter, "")
            nodes.append(
                Node(
                    id=f"{prefix}:ch{chapter}",
                    doc_id=prefix,
                    kind="chapter",
                    label=f"{doc.short_title}, Chapter {chapter}",
                    number=chapter,
                    title=ch_title,
                    order=order,
                    chapter=chapter,
                    breadcrumb=doc.short_title,
                    source_url=doc.url,
                )
            )
            order += 1

        sec_id = f"{prefix}:s{number}"
        breadcrumb = doc.short_title
        if chapter:
            breadcrumb += f" > Chapter {chapter}: {arr.chapter_titles.get(chapter, '')}"
        breadcrumb += f" > Section {number}: {title}"
        paras = html_to_paras(body)
        omitted = (not paras) or bool(OMITTED_RE.match(title)) or number in arr.omitted
        result = build(paras)
        if result.warnings:
            warnings[sec_id] = result.warnings
        real_gaps = [g for g in result.gaps if not _explained_by_footnote(g, footnotes)]
        if real_gaps:
            gaps[sec_id] = real_gaps
        omitted_by_note = len(result.gaps) - len(real_gaps)
        if omitted_by_note:
            noted_omissions[sec_id] = omitted_by_note
        nodes.append(
            Node(
                id=sec_id,
                doc_id=prefix,
                kind="section",
                label=f"{doc.short_title}, Section {number}",
                number=number,
                title=title,
                text="\n".join(result.root.texts),
                section_id=sec_id,
                order=order,
                chapter=chapter,
                breadcrumb=breadcrumb,
                omitted=omitted,
                footnotes=footnotes,
                source_url=f"https://indiacode.gov.in/items/{record['uuid']}",
            )
        )
        order += 1
        seen_ids: set[str] = {sec_id}
        for tn in walk(result.root):
            node_id = _unique(f"{sec_id}{tn.cite}", seen_ids, warnings.setdefault(sec_id, []))
            parent_id = _parent_id(tn, sec_id)
            nodes.append(
                Node(
                    id=node_id,
                    doc_id=prefix,
                    kind=tn.kind,
                    label=_label(doc.short_title, number, tn),
                    number=tn.key.token if tn.key else None,
                    text="\n".join(tn.texts),
                    parent_id=parent_id,
                    section_id=sec_id,
                    order=order,
                    chapter=chapter,
                    breadcrumb=breadcrumb,
                )
            )
            order += 1
        if not warnings.get(sec_id):
            warnings.pop(sec_id, None)

    for number, body in parse_schedules(text, arr.body_start_line):
        sch_id = f"{prefix}:sch{number}"
        first_line = body.splitlines()[0] if body else ""
        nodes.append(
            Node(
                id=sch_id,
                doc_id=prefix,
                kind="schedule",
                label=f"{doc.short_title}, Schedule {number}",
                number=number,
                title=first_line[:200],
                text=body,
                section_id=sch_id,
                order=order,
                breadcrumb=f"{doc.short_title} > Schedule {number}",
                source_url=doc.url,
            )
        )
        order += 1

    api_numbers = {n.number for n in nodes if n.kind == "section" and n.number}
    missing = [s for s in arr.sections if s not in api_numbers]
    section_gaps = _section_gaps(sorted(api_numbers, key=_section_sort_key), arr.omitted)
    omitted_list = sorted(
        {n.number for n in nodes if n.kind == "section" and n.omitted and n.number}
        | {s for s in missing if s in arr.omitted},
        key=_section_sort_key,
    )
    return ActParse(
        noted_omissions=noted_omissions,
        nodes=nodes,
        warnings=warnings,
        gaps=gaps,
        section_gaps=section_gaps,
        omitted=omitted_list,
        missing_sections=[s for s in missing if s not in arr.omitted],
        law_as_of=law_as_of,
        amendments_through=max(all_wef) if all_wef else None,
    )


GAP_RE = re.compile(r"\((\w+)\) -> \((\w+)\)")


def _explained_by_footnote(gap: str, footnotes: list[str]) -> bool:
    """A gap is a known omission if a footnote says the missing unit was omitted."""
    m = GAP_RE.search(gap)
    if not m:
        return False
    notes = " ".join(footnotes).lower()
    if "omitted" not in notes:
        return False
    before, after = m.group(1), m.group(2)
    # Accept the gap if a note about an omission names a unit between the two markers.
    return any(
        "omitted" in note.lower() and _names_unit_between(note.lower(), before, after)
        for note in footnotes
    )


def _names_unit_between(note: str, before: str, after: str) -> bool:
    for token in re.findall(r"\((\w+)\)", note):
        if token in {before, after}:
            continue
        if before.isdigit() and token.isdigit() and int(before) < int(token) < int(after):
            return True
        if before.isalpha() and token.isalpha() and before < token < after:
            return True
    return False


def _section_gaps(numbers: list[str], omitted: set[str]) -> list[str]:
    gaps: list[str] = []
    bases = sorted({_section_sort_key(n)[0] for n in numbers})
    omitted_bases = {_section_sort_key(n)[0] for n in omitted if not _section_sort_key(n)[1]}
    for prev, cur in itertools.pairwise(bases):
        for missing in range(prev + 1, cur):
            if missing not in omitted_bases:
                gaps.append(str(missing))
    return gaps


def _unique(node_id: str, seen: set[str], warns: list[str]) -> str:
    if node_id not in seen:
        seen.add(node_id)
        return node_id
    n = 2
    while f"{node_id}#{n}" in seen:
        n += 1
    warns.append(f"duplicate id {node_id}")
    seen.add(f"{node_id}#{n}")
    return f"{node_id}#{n}"


def _parent_id(tn: TreeNode, sec_id: str) -> str:
    parent = tn.parent
    if parent is None or parent.kind == "section":
        return sec_id
    return f"{sec_id}{parent.cite}"


def _label(short_title: str, number: str, tn: TreeNode) -> str:
    cite = tn.cite
    if ":" in cite:
        base, extra = cite.split(":", 1)
        m = re.match(r"(proviso|expl)(\d+)", extra)
        word = "proviso" if m and m.group(1) == "proviso" else "Explanation"
        ordinal = m.group(2) if m else ""
        return f"{short_title}, Section {number}{base}, {word} {ordinal}".rstrip()
    return f"{short_title}, Section {number}{cite}"


def load_raw(path_json: str, path_text: str) -> tuple[dict[str, Any], str]:
    with open(path_json, encoding="utf-8") as fh:
        payload: dict[str, Any] = json.load(fh)
    with open(path_text, encoding="utf-8") as fh:
        text = fh.read()
    return payload, text
