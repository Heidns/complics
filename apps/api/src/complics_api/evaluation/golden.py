"""The golden set (eval/golden/questions.yaml)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict

from complics_api.ingest.paths import ROOT

GOLDEN = ROOT / "eval" / "golden" / "questions.yaml"
Category = Literal[
    "exact", "conceptual", "procedural", "multi_section", "out_of_scope", "false_premise"
]


class Label(BaseModel):
    model_config = ConfigDict(extra="forbid")

    method: Literal["backwards", "faq", "out_of_scope", "false_premise"]
    evidence: str
    source_url: str | None = None


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    category: Category
    question: str
    gold: list[str]
    expected: Literal["answer", "abstain", "correct_premise"] = "answer"
    label: Label
    rules_text: str | None = None
    confirmed: bool = False


class GoldenSet(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int
    questions: list[Question]


def load_golden(path: Path = GOLDEN) -> GoldenSet:
    return GoldenSet.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
