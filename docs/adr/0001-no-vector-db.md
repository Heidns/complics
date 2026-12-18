# ADR 0001: No vector database

- Status: accepted
- Date: 2026-12-18

## Context

CompliCS answers questions over a small, slowly changing corpus: the Companies Act 2013,
the LLP Act 2008, a few sets of Rules and a forms registry. That is thousands of chunks,
not millions. The deployment target is a free tier (Render first, Cloud Run as fallback)
with about 512 MB of memory, and every extra service is another thing to host, pay for
and keep alive.

v1 used ChromaDB. It added a running service and a persistence directory without
buying anything a corpus this size needs.

## Decision

No vector database. Retrieval uses:

- SQLite FTS5 (BM25) for lexical search,
- exact cosine similarity in NumPy over a matrix of precomputed embeddings,
- an exact-identifier channel (section numbers, rule numbers, form codes),

fused with weighted reciprocal rank fusion. The index (SQLite file plus `.npy` matrix)
is built offline by `make ingest` and baked into the Docker image. It is read-only at
runtime.

## Consequences

- Exact search, so no approximate-nearest-neighbour recall loss and nothing to tune.
- One process, no network hop, no extra free-tier service.
- Updating the corpus means rebuilding the index and redeploying the image. That fits
  a corpus that changes by amendment, a few times a year.
- Memory grows linearly with chunks × dimensions. Revisit this ADR if the matrix
  passes about 100 MB, or if the corpus needs updating without a redeploy.
