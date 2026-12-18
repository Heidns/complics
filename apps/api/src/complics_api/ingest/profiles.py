"""Per-document parser profiles (data/profiles/<doc_id>.yaml).

The parser code is shared; a profile holds what differs between documents: the source
format, chunk size, and the numbering gaps a human has checked and accepted (with the
reason), so the parse report can tell known omissions from parser errors.
"""

from __future__ import annotations

from typing import Any, Literal, cast

import yaml
from pydantic import BaseModel, ConfigDict, Field

from complics_api.ingest.paths import PROFILES


class KnownGap(BaseModel):
    model_config = ConfigDict(extra="forbid")

    where: str
    reason: str


class ExcludedSchedule(BaseModel):
    """A Schedule kept as a citable node but left out of the search index."""

    model_config = ConfigDict(extra="forbid")

    number: str
    reason: str


class OcrFix(BaseModel):
    """A regex correction applied to one joined line of OCR text, with its reason."""

    model_config = ConfigDict(extra="forbid")

    pattern: str
    repl: str
    reason: str


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str
    format: Literal["indiacode_html", "gazette_pdf"]
    # gazette_pdf only: 0-based inclusive page range of the English rule text, the Act
    # the rules are made under (for "section N" references), and OCR corrections.
    pages: tuple[int, int] | None = None
    parent_act: str | None = None
    ocr_fixes: list[OcrFix] = Field(default_factory=list[OcrFix])
    chunk_max_chars: int = 1200
    known_gaps: list[KnownGap] = Field(default_factory=list[KnownGap])
    excluded_schedules: list[ExcludedSchedule] = Field(default_factory=list[ExcludedSchedule])


def load_profile(doc_id: str) -> Profile:
    path = PROFILES / f"{doc_id}.yaml"
    raw = cast(dict[str, Any], yaml.safe_load(path.read_text(encoding="utf-8")))
    return Profile.model_validate(raw)
