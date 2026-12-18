"""Build the read-only search index (data/build/index.sqlite) from the parsed JSONL.

One SQLite file holds everything retrieval needs except the embedding matrix:
- `chunks` + `chunks_fts` (FTS5, BM25) for keyword search,
- `nodes` and `chunk_nodes` for exact citation lookup,
- `refs` and `terms` for pulling in cross-referenced sections and definitions,
- `forms` from the registry, `documents` and `meta` for the law-as-of date and hashes.

Embeddings (`embeddings.npy`) are added in Phase 2.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from complics_api.ingest.forms import load_forms
from complics_api.ingest.manifest import load_manifest
from complics_api.ingest.paths import BUILD, PARSED
from complics_api.ingest.pipeline import load_parsed

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE documents (
  doc_id TEXT PRIMARY KEY, title TEXT, short_title TEXT, url TEXT,
  law_as_of TEXT, amendments_through TEXT, sha256 TEXT
);
CREATE TABLE nodes (
  id TEXT PRIMARY KEY, doc_id TEXT, kind TEXT, label TEXT, number TEXT, title TEXT,
  parent_id TEXT, section_id TEXT, ord INTEGER, chapter TEXT, breadcrumb TEXT,
  omitted INTEGER, text TEXT, source_url TEXT, footnotes TEXT
);
CREATE TABLE chunks (
  rowid INTEGER PRIMARY KEY, id TEXT UNIQUE, doc_id TEXT, section_id TEXT, kind TEXT,
  heading TEXT, text TEXT, fallback INTEGER
);
CREATE TABLE chunk_nodes (chunk_id TEXT, node_id TEXT, PRIMARY KEY (chunk_id, node_id));
CREATE INDEX chunk_nodes_by_node ON chunk_nodes (node_id);
CREATE TABLE refs (from_id TEXT, to_id TEXT, kind TEXT, raw TEXT, resolved INTEGER);
CREATE INDEX refs_by_from ON refs (from_id);
CREATE TABLE terms (term TEXT, node_id TEXT);
CREATE INDEX terms_by_term ON terms (term);
CREATE TABLE forms (
  form_id TEXT PRIMARY KEY, title TEXT, governing TEXT, rules TEXT, timeline TEXT,
  timeline_source TEXT, notes TEXT, sources TEXT
);
CREATE VIRTUAL TABLE chunks_fts USING fts5(
  heading, text, content='chunks', content_rowid='rowid',
  tokenize = "porter unicode61 tokenchars '-'"
);
"""


def inputs_hash() -> str:
    """Hash of everything the index is built from, so /version can report it."""
    digest = hashlib.sha256()
    for path in sorted(PARSED.glob("*.jsonl")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def build_index(out: Path | None = None) -> Path:
    out = out or BUILD / "index.sqlite"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    nodes, chunks, refs, terms = load_parsed()
    manifest = load_manifest()
    forms = load_forms()

    con = sqlite3.connect(tmp)
    try:
        con.executescript(SCHEMA)
        law_dates = [d.law_as_of for d in manifest.documents if d.law_as_of]
        con.executemany(
            "INSERT INTO meta VALUES (?, ?)",
            [
                ("inputs_sha256", inputs_hash()),
                ("law_as_of", min(law_dates) if law_dates else ""),
                ("schema_version", "1"),
            ],
        )
        con.executemany(
            "INSERT INTO documents VALUES (?,?,?,?,?,?,?)",
            [
                (
                    d.doc_id,
                    d.title,
                    d.short_title,
                    d.url,
                    d.law_as_of,
                    d.amendments_through,
                    d.sha256,
                )
                for d in manifest.documents
            ],
        )
        con.executemany(
            "INSERT INTO nodes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    n.id,
                    n.doc_id,
                    n.kind,
                    n.label,
                    n.number,
                    n.title,
                    n.parent_id,
                    n.section_id,
                    n.order,
                    n.chapter,
                    n.breadcrumb,
                    int(n.omitted),
                    n.text,
                    n.source_url,
                    json.dumps(n.footnotes, ensure_ascii=False),
                )
                for n in nodes
            ],
        )
        con.executemany(
            "INSERT INTO chunks (id, doc_id, section_id, kind, heading, text, fallback) "
            "VALUES (?,?,?,?,?,?,?)",
            [
                (c.id, c.doc_id, c.section_id, c.kind, c.heading, c.text, int(c.fallback))
                for c in chunks
            ],
        )
        con.executemany(
            "INSERT OR IGNORE INTO chunk_nodes VALUES (?, ?)",
            [(c.id, nid) for c in chunks for nid in c.node_ids],
        )
        con.execute(
            "INSERT INTO chunks_fts (rowid, heading, text) SELECT rowid, heading, text FROM chunks"
        )
        con.executemany(
            "INSERT INTO refs VALUES (?,?,?,?,?)",
            [(r.from_id, r.to_id, r.kind, r.raw, int(r.resolved)) for r in refs],
        )
        con.executemany("INSERT INTO terms VALUES (?, ?)", [(t.term, t.node_id) for t in terms])
        con.executemany(
            "INSERT INTO forms VALUES (?,?,?,?,?,?,?,?)",
            [
                (
                    f.form_id,
                    f.title,
                    json.dumps(f.governing),
                    f.rules,
                    f.timeline,
                    f.timeline_source,
                    f.notes,
                    json.dumps([s.model_dump() for s in f.sources], ensure_ascii=False),
                )
                for f in forms.forms
            ],
        )
        con.execute("INSERT INTO chunks_fts(chunks_fts) VALUES ('optimize')")
        con.commit()
        con.execute("VACUUM")
    finally:
        con.close()
    tmp.replace(out)
    return out
