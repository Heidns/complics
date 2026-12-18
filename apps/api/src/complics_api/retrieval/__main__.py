"""Offline steps for retrieval.

uv run python -m complics_api.retrieval embed [--embedder ollama:nomic-embed-text]
uv run python -m complics_api.retrieval fetch-models
"""

from __future__ import annotations

import argparse
import hashlib
import json

import numpy as np

from complics_api.ingest.paths import EMBEDDINGS
from complics_api.ingest.pipeline import load_parsed
from complics_api.retrieval.embed import make_embedder, slug
from complics_api.retrieval.rerank import fetch_models
from complics_api.settings import load_env_file

BATCH = 32


def embed(spec: str | None) -> None:
    load_env_file()
    embedder = make_embedder(spec)
    _, chunks, _, _ = load_parsed()
    texts = [f"{c.heading}\n{c.text}" for c in chunks]
    digest = hashlib.sha256("\x00".join(texts).encode()).hexdigest()
    out = EMBEDDINGS / slug(embedder.name)
    meta_path = out / "meta.json"
    if meta_path.exists() and json.loads(meta_path.read_text())["chunks_sha256"] == digest:
        print(f"{embedder.name}: embeddings are up to date")
        return
    out.mkdir(parents=True, exist_ok=True)
    # Resume after a quota error: finished batches are kept in partial.npy.
    partial = out / "partial.npy"
    partial_meta = out / "partial.json"
    vectors: list[np.ndarray] = []
    if partial.exists() and json.loads(partial_meta.read_text())["chunks_sha256"] == digest:
        vectors = list(np.load(partial))
        print(f"resuming at {len(vectors)}/{len(texts)}")
    for start in range(len(vectors), len(texts), BATCH):
        vectors.extend(embedder.embed_documents(texts[start : start + BATCH]))
        np.save(partial, np.vstack(vectors).astype(np.float32))
        partial_meta.write_text(json.dumps({"chunks_sha256": digest}), encoding="utf-8")
        print(f"  {min(start + BATCH, len(texts))}/{len(texts)}", end="\r")
    matrix = np.vstack(vectors).astype(np.float16)
    np.save(out / "chunks.npy", matrix)
    (out / "ids.json").write_text(json.dumps([c.id for c in chunks]), encoding="utf-8")
    meta = {
        "embedder": embedder.name,
        "dim": int(matrix.shape[1]),
        "chunks": len(chunks),
        "chunks_sha256": digest,
    }
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    partial.unlink(missing_ok=True)
    partial_meta.unlink(missing_ok=True)
    print(f"{embedder.name}: {matrix.shape} -> {out}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="complics_api.retrieval")
    parser.add_argument("command", choices=["embed", "fetch-models"])
    parser.add_argument("--embedder", default=None)
    args = parser.parse_args(argv)
    if args.command == "embed":
        embed(args.embedder)
    else:
        fetch_models()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
