"""The hand-written forms registry (data/forms.yaml)."""

from __future__ import annotations

from typing import Any, cast

import yaml
from pydantic import BaseModel, ConfigDict, Field

from complics_api.ingest.paths import FORMS


class FormSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str
    quote: str


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid")

    form_id: str
    title: str
    governing: list[str] = Field(default_factory=list)
    rules: str | None = None
    timeline: str | None = None
    timeline_source: str | None = None
    notes: str | None = None
    sources: list[FormSource] = Field(min_length=1)


class FormsRegistry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int
    forms: list[Form]


def load_forms() -> FormsRegistry:
    raw = cast(dict[str, Any], yaml.safe_load(FORMS.read_text(encoding="utf-8")))
    return FormsRegistry.model_validate(raw)
