"""Download source documents into data/raw/ and record their hashes in the manifest."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from complics_api.ingest import indiacode
from complics_api.ingest.manifest import (
    Amendment,
    Manifest,
    SourceDoc,
    load_manifest,
    save_manifest,
)
from complics_api.ingest.paths import RAW
from complics_api.ingest.profiles import load_profile


def raw_path(doc: SourceDoc) -> Path:
    return RAW / doc.doc_id / "indiacode.json"


def raw_text_path(doc: SourceDoc) -> Path:
    return RAW / doc.doc_id / "act.txt"


def fetch_indiacode(doc: SourceDoc) -> dict[str, Any]:
    if doc.act_id is None or doc.item_uuid is None:
        msg = f"{doc.doc_id}: India Code sources need act_id and item_uuid"
        raise ValueError(msg)
    return {
        "act": indiacode.fetch_item(doc.item_uuid),
        "sections": indiacode.fetch_collection(doc.act_id, "SECTION"),
    }


def canonical_bytes(payload: dict[str, Any]) -> bytes:
    """Stable serialisation, so the hash changes only when the content does."""
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1).encode("utf-8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fetch_doc(doc: SourceDoc) -> tuple[bytes, bytes, str]:
    """Return (sections JSON, full text, combined sha256) for one document."""
    if doc.source != "indiacode" or doc.item_uuid is None:
        msg = f"{doc.doc_id}: unsupported source {doc.source!r}"
        raise ValueError(msg)
    data = canonical_bytes(fetch_indiacode(doc))
    _, text = indiacode.fetch_act_text(doc.item_uuid)
    text_bytes = text.encode("utf-8")
    return data, text_bytes, sha256(sha256(data).encode() + sha256(text_bytes).encode())


def pdf_path(doc: SourceDoc) -> Path:
    return RAW / doc.doc_id / "source.pdf"


def fetch_pdf(doc: SourceDoc, parent_act_id: str | None) -> bool:
    """Copy an owner-supplied PDF into data/raw and list the amendments not applied to it.

    Returns False when the file is not on this machine (e.g. in CI): the document keeps
    its committed parse output and hash.
    """
    if doc.local_path is None or not Path(doc.local_path).is_file():
        print(f"{doc.doc_id}: source PDF not available here ({doc.local_path}); skipped")
        return False
    data = Path(doc.local_path).read_bytes()
    target = pdf_path(doc)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    digest = sha256(data)
    if digest != doc.sha256:
        doc.sha256 = digest
        doc.retrieved_at = datetime.now(UTC).date().isoformat()
    if parent_act_id and doc.amendment_query:
        doc.amendments_not_applied = [
            Amendment(
                title=r["title"],
                date=r["date"],
                url=f"https://indiacode.gov.in/items/{r['uuid']}",
            )
            for r in indiacode.search_rules(parent_act_id, doc.amendment_query)
            # Everything matching the query except the principal notification itself;
            # some amendments are titled without "Amendment" on India Code.
            if not doc.url.endswith(r["uuid"])
        ]
    print(f"{doc.doc_id}: {len(data):,} bytes, sha256 {digest[:12]}")
    return True


def run(doc_ids: list[str] | None = None) -> Manifest:
    manifest = load_manifest()
    act_ids = {d.doc_id: d.act_id for d in manifest.documents}
    for doc in manifest.documents:
        if doc_ids and doc.doc_id not in doc_ids:
            continue
        if doc.source == "pdf":
            parent = load_profile(doc.doc_id).parent_act
            fetch_pdf(doc, act_ids.get(parent) if parent else None)
            continue
        data, text, digest = fetch_doc(doc)
        path = raw_path(doc)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        raw_text_path(doc).write_bytes(text)
        if digest != doc.sha256:
            doc.sha256 = digest
            doc.retrieved_at = datetime.now(UTC).date().isoformat()
        print(f"{doc.doc_id}: {len(data):,} bytes, sha256 {digest[:12]}")
    save_manifest(manifest)
    return manifest
