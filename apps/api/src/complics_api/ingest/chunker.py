"""Structure-aware chunking.

A chunk is a whole section. A section longer than `max_chars` is split at sub-section
boundaries (then clause boundaries, and so on), never inside a paragraph. Every part
repeats the lead-in text of the units above it, so a clause never loses the sentence
that introduces it. Schedules have no parsed structure; they are split on line
boundaries and flagged as fallback chunks.
"""

from __future__ import annotations

import re
from collections import defaultdict

from complics_api.ingest.models import Chunk, Node


def _full_text(node: Node, children: dict[str, list[Node]]) -> str:
    parts = [node.text] if node.text else []
    for child in children.get(node.id, []):
        parts.append(_full_text(child, children))
    return "\n".join(p for p in parts if p)


def _ids(node: Node, children: dict[str, list[Node]]) -> list[str]:
    out = [node.id]
    for child in children.get(node.id, []):
        out.extend(_ids(child, children))
    return out


def _split(
    node: Node, lead: str, children: dict[str, list[Node]], max_chars: int
) -> list[tuple[str, list[str]]]:
    """Split a node into (text, node_ids) groups no longer than max_chars where possible."""
    own_lead = "\n".join(p for p in (lead, node.text) if p)
    kids = children.get(node.id, [])
    if not kids:
        return [(own_lead, [node.id])]
    groups: list[tuple[str, list[str]]] = []
    current_text: list[str] = []
    current_ids: list[str] = []

    def flush() -> None:
        if current_ids:
            body = "\n".join(current_text)
            groups.append(("\n".join(p for p in (own_lead, body) if p), list(current_ids)))
            current_text.clear()
            current_ids.clear()

    for kid in kids:
        kid_text = _full_text(kid, children)
        if len(kid_text) + len(own_lead) > max_chars and children.get(kid.id):
            flush()
            groups.extend(_split(kid, own_lead, children, max_chars))
            continue
        size = len(own_lead) + sum(len(t) + 1 for t in current_text) + len(kid_text)
        if current_ids and size > max_chars:
            flush()
        current_text.append(kid_text)
        current_ids.extend(_ids(kid, children))
    flush()
    # The node itself is covered by its first group.
    if groups and node.id not in groups[0][1]:
        groups[0] = (groups[0][0], [node.id, *groups[0][1]])
    return groups


def chunk_nodes(nodes: list[Node], max_chars: int) -> list[Chunk]:
    children: dict[str, list[Node]] = defaultdict(list)
    for node in sorted(nodes, key=lambda n: n.order):
        if node.parent_id and node.kind not in {
            "section",
            "rule",
            "chapter",
            "schedule",
            "preamble",
        }:
            children[node.parent_id].append(node)

    chunks: list[Chunk] = []
    for node in sorted(nodes, key=lambda n: n.order):
        if node.kind in {"section", "rule"}:
            full = _full_text(node, children)
            if node.omitted or not full.strip():
                continue
            heading = node.breadcrumb
            if len(full) <= max_chars:
                chunks.append(
                    Chunk(
                        id=node.id,
                        doc_id=node.doc_id,
                        section_id=node.id,
                        node_ids=_ids(node, children),
                        kind="section",
                        heading=heading,
                        text=full,
                    )
                )
                continue
            for i, (text, ids) in enumerate(_split(node, "", children, max_chars), start=1):
                chunks.append(
                    Chunk(
                        id=f"{node.id}#{i}",
                        doc_id=node.doc_id,
                        section_id=node.id,
                        node_ids=ids,
                        kind="section_part",
                        heading=heading,
                        text=text,
                    )
                )
        elif node.kind == "schedule":
            chunks.extend(_chunk_schedule(node, max_chars))
    return chunks


SCHED_NEW_PARA_RE = re.compile(
    r"^(?:\d*\[?\(\w{1,5}\)|[IVX]+\.\s|PART\b|Part\b|Division\b|DIVISION\b|TABLE\b|Table\b|"
    r"Provided\b|Explanation\b|Note\b|NOTE\b|\d+\.\s)"
)
SCHED_HEADING_RE = re.compile(
    r"^(?:[IVX]+\.\s+\S.{0,90}|PART\s+[IVX]+.*|Part\s+[IVX]+.*|DIVISION\s+[IVX]+.*|Division\s+[IVX]+.*|TABLE\s+[A-Z].*|Table\s+[A-Z].*)$"
)
FOOTNOTE_MARK_RE = re.compile(r"\b\d{1,2}\[")


def schedule_paragraphs(text: str) -> list[str]:
    """Undo the PDF's hard line wraps: start a paragraph only at a marker or heading."""
    paras: list[str] = []
    for raw in text.splitlines():
        line = FOOTNOTE_MARK_RE.sub("[", raw.strip())
        if not line:
            continue
        if paras and not SCHED_NEW_PARA_RE.match(line) and not line.isupper():
            paras[-1] = f"{paras[-1]} {line}"
        else:
            paras.append(line)
    return paras


def _chunk_schedule(node: Node, max_chars: int) -> list[Chunk]:
    """Schedules are tables, forms and codes without statute numbering: split on
    paragraph boundaries, carry the nearest heading, and flag the chunks as fallback."""
    out: list[Chunk] = []
    buf: list[str] = []
    heading = ""

    def emit() -> None:
        if buf:
            head = node.breadcrumb + (f" > {heading}" if heading else "")
            out.append(
                Chunk(
                    id=f"{node.id}#{len(out) + 1}",
                    doc_id=node.doc_id,
                    section_id=node.id,
                    node_ids=[node.id],
                    kind="schedule",
                    heading=head,
                    text="\n".join(buf),
                    fallback=True,
                )
            )
            buf.clear()

    for para in schedule_paragraphs(node.text):
        if SCHED_HEADING_RE.match(para) or (para.isupper() and len(para) < 120):
            emit()
            heading = para[:120]
            buf.append(para)
            continue
        if buf and sum(len(b) + 1 for b in buf) + len(para) > max_chars:
            emit()
        buf.append(para)
    emit()
    return out
