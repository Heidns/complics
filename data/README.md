# data/

- `sources.yaml` (Phase 1): where each source document comes from (India Code, MCA), with
  retrieval date and checksum.
- `raw/` (git-ignored): downloaded source files.
- `build/` (git-ignored): the built index (SQLite FTS5 + embeddings matrix).
