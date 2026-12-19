"""Read-only view of the index artifact: index.sqlite plus the embedding matrix."""

from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import numpy.typing as npt


@dataclass(frozen=True)
class ChunkRow:
    rowid: int
    id: str
    doc_id: str
    section_id: str
    kind: str
    heading: str
    text: str


class IndexStore:
    """Everything is loaded at start-up; the index is a few MB."""

    def __init__(self, sqlite_path: Path, embeddings_dir: Path | None = None) -> None:
        self.sqlite_uri = f"file:{sqlite_path.as_posix()}?mode=ro"
        self._local = threading.local()
        rows = self.con.execute(
            "SELECT rowid, id, doc_id, section_id, kind, heading, text FROM chunks ORDER BY rowid"
        ).fetchall()
        self.chunks = [ChunkRow(*r) for r in rows]
        self.by_id = {c.id: c for c in self.chunks}
        self.by_rowid = {c.rowid: c for c in self.chunks}
        self.node_ids = {r[0] for r in self.con.execute("SELECT id FROM nodes")}
        self.node_meta: dict[str, tuple[str, str]] = {
            r[0]: (r[1] or "", r[2] or "")
            for r in self.con.execute(
                "SELECT id, label, source_url FROM nodes WHERE kind IN ('section', 'rule', "
                "'schedule')"
            )
        }
        self.chunks_by_node: dict[str, list[str]] = {}
        self.nodes_by_chunk: dict[str, list[str]] = {}
        for chunk_id, node_id in self.con.execute(
            "SELECT chunk_id, node_id FROM chunk_nodes ORDER BY rowid"
        ):
            self.chunks_by_node.setdefault(node_id, []).append(chunk_id)
            self.nodes_by_chunk.setdefault(chunk_id, []).append(node_id)
        self.chunks_by_section: dict[str, list[str]] = {}
        for c in self.chunks:
            self.chunks_by_section.setdefault(c.section_id, []).append(c.id)
        self.refs_by_node: dict[str, list[str]] = {}
        for from_id, to_id in self.con.execute(
            "SELECT from_id, to_id FROM refs WHERE resolved = 1 AND kind != 'form'"
        ):
            self.refs_by_node.setdefault(from_id, []).append(to_id)
        self.form_chunks: dict[str, list[str]] = {}
        for to_id, from_id in self.con.execute(
            "SELECT to_id, from_id FROM refs WHERE kind = 'form'"
        ):
            form = to_id.removeprefix("FORM:")
            self.form_chunks.setdefault(form, []).extend(self.chunks_by_node.get(from_id, []))
        for form_id, governing in self.con.execute("SELECT form_id, governing FROM forms"):
            for node_id in json.loads(governing):
                self.form_chunks.setdefault(form_id, []).extend(self.chunks_for(node_id))
        self.embeddings: npt.NDArray[np.float32] | None = None
        self.embedder_name: str | None = None
        if embeddings_dir is not None:
            self.load_embeddings(embeddings_dir)

    @property
    def con(self) -> sqlite3.Connection:
        """One read-only connection per thread: a sqlite3 connection must not run two
        statements at once, and requests retrieve in parallel worker threads."""
        con: sqlite3.Connection | None = getattr(self._local, "con", None)
        if con is None:
            con = sqlite3.connect(self.sqlite_uri, uri=True, check_same_thread=False)
            self._local.con = con
        return con

    def load_embeddings(self, directory: Path) -> None:
        ids: list[str] = json.loads((directory / "ids.json").read_text(encoding="utf-8"))
        matrix = np.load(directory / "chunks.npy").astype(np.float32)
        position = {cid: i for i, cid in enumerate(ids)}
        missing = [c.id for c in self.chunks if c.id not in position]
        if missing:
            msg = f"{len(missing)} chunks have no embedding (first: {missing[0]}); re-run embed"
            raise ValueError(msg)
        ordered = matrix[[position[c.id] for c in self.chunks]]
        norms = np.sqrt((ordered * ordered).sum(axis=1, keepdims=True))
        self.embeddings = ordered / np.maximum(norms, 1e-12)
        meta = json.loads((directory / "meta.json").read_text(encoding="utf-8"))
        self.embedder_name = str(meta["embedder"])

    def refs_from_chunk(self, chunk_id: str) -> list[str]:
        """Resolved cross-references made by the nodes in a chunk, outside its section."""
        section = self.by_id[chunk_id].section_id
        out: list[str] = []
        for node_id in self.nodes_by_chunk.get(chunk_id, []):
            for target in self.refs_by_node.get(node_id, []):
                inside = target == section or target.startswith((f"{section}(", f"{section}:"))
                if not inside and target not in out:
                    out.append(target)
        return out

    def chunks_for(self, node_id: str) -> list[str]:
        """Chunks holding a node; for a section, all of its chunks."""
        return self.chunks_by_node.get(node_id) or self.chunks_by_section.get(node_id, [])
