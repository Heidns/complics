"""Download source documents into data/raw/ and record their hashes in the manifest."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from complics_api.ingest import indiacode
from complics_api.ingest.manifest import Manifest, SourceDoc, load_manifest, save_manifest
from complics_api.ingest.paths import RAW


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


def run(doc_ids: list[str] | None = None) -> Manifest:
    manifest = load_manifest()
    for doc in manifest.documents:
        if doc_ids and doc.doc_id not in doc_ids:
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
