"""The source manifest (data/manifest.yaml): where each document comes from and its hash."""

from __future__ import annotations

from typing import Any, Literal, cast

import yaml
from pydantic import BaseModel, ConfigDict

from complics_api.ingest.paths import MANIFEST


class Amendment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    date: str
    url: str


class SourceDoc(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str
    title: str
    short_title: str
    kind: Literal["act", "rules"]
    source: Literal["indiacode", "pdf"]
    url: str
    act_id: str | None = None
    item_uuid: str | None = None
    # pdf sources: the owner-supplied file this text is parsed from (outside the repo).
    local_path: str | None = None
    # pdf sources: India Code query that lists later amendment notifications.
    amendment_query: str | None = None
    status: str | None = None
    # Filled in by `ingest fetch`:
    retrieved_at: str | None = None
    sha256: str | None = None
    # Filled in by `ingest parse`: latest "w.e.f." date found in the amendment footnotes.
    amendments_through: str | None = None
    # Filled in by `ingest parse`: the "As on" date printed on the official text.
    law_as_of: str | None = None
    notes: str | None = None
    # Filled in by `ingest fetch` for pdf sources: amendments NOT applied to the text.
    amendments_not_applied: list[Amendment] | None = None


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = 1
    documents: list[SourceDoc]

    def get(self, doc_id: str) -> SourceDoc:
        for doc in self.documents:
            if doc.doc_id == doc_id:
                return doc
        raise KeyError(doc_id)


HEADER = (
    "# Source manifest. Hand-edited fields: doc_id, title, short_title, kind, source, url,\n"
    "# act_id, item_uuid, notes. `make ingest` fills retrieved_at, sha256 and\n"
    "# amendments_through. The monthly source-check workflow compares sha256.\n"
)


def load_manifest() -> Manifest:
    raw = cast(dict[str, Any], yaml.safe_load(MANIFEST.read_text(encoding="utf-8")))
    return Manifest.model_validate(raw)


def save_manifest(manifest: Manifest) -> None:
    body = yaml.safe_dump(
        manifest.model_dump(exclude_none=True), sort_keys=False, allow_unicode=True, width=100
    )
    MANIFEST.write_text(HEADER + body, encoding="utf-8")
