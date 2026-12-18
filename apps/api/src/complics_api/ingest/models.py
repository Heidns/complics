"""Data model for parsed legal text: one tree of nodes per document."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

NodeKind = Literal[
    "chapter",
    "section",
    "rule",
    "subsection",
    "clause",
    "subclause",
    "item",
    "proviso",
    "explanation",
    "schedule",
    "preamble",
]


class Node(BaseModel):
    """A citable unit of law.

    `id` is the canonical citation ID, e.g. `CA2013:s164(2)(a)`. `text` holds only the
    node's own paragraphs; a section's full text is its own text followed by its
    descendants in `order`.
    """

    model_config = ConfigDict(extra="forbid")

    id: str
    doc_id: str
    kind: NodeKind
    label: str
    number: str | None = None
    title: str | None = None
    text: str = ""
    parent_id: str | None = None
    section_id: str | None = None
    order: int
    chapter: str | None = None
    breadcrumb: str = ""
    omitted: bool = False
    footnotes: list[str] = Field(default_factory=list)
    source_url: str | None = None


class Chunk(BaseModel):
    """A retrieval unit: a whole section, or a run of its sub-sections."""

    model_config = ConfigDict(extra="forbid")

    id: str
    doc_id: str
    section_id: str
    node_ids: list[str]
    kind: Literal["section", "section_part", "schedule"]
    heading: str
    text: str
    fallback: bool = False

    @property
    def embed_text(self) -> str:
        return f"{self.heading}\n{self.text}"


class CrossRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    from_id: str
    to_id: str
    kind: Literal["section", "form", "rule"]
    raw: str
    resolved: bool


class Term(BaseModel):
    model_config = ConfigDict(extra="forbid")

    term: str
    node_id: str
