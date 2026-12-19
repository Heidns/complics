# ADR 0003: Accept the Gemini free-tier cap for query embeddings, and cache repeats

- Status: accepted (owner decision, 2026-12-18)
- Phase: decided in Phase 2, built in Phase 3

## Context
In production, only the question is embedded at request time (ADR 0001, plan doc), using
the Gemini embedding API. The free tier allows 100 embedded texts a minute and 1,000 a
day per project and model; each text counts as one request, even inside a batch. This
was measured in Phase 2, when embedding the corpus hit the daily limit at 800 chunks.

So the live site can embed about 1,000 new questions a day. The alternatives were
enabling billing on the Google project (a fraction of a cent per thousand queries), or
running a local embedding model in the container (breaks the plan's "no model in RAM
for embeddings" rule and the 400 MB memory budget).

## Decision
Stay on the free tier.
- Normalise the question (case, whitespace, punctuation) and cache its embedding: an
  in-memory LRU, plus the precomputed embeddings of the example questions shown on the
  landing page, which never call the API.
- Past the cap (the API returns 429 with a daily quota), answer with a friendly "busy,
  try again tomorrow" message instead of an error, and log the cap hit (structlog and a
  Langfuse event) so it shows up in monitoring.
- The exact-citation and BM25 channels still work without an embedding; whether to
  serve BM25 + exact results past the cap instead of the busy message is measured in
  Phase 3 (the ablation row `exact+bm25` plus rerank).

## Consequences
- Cost stays $0. Capacity is about 1,000 new questions a day plus unlimited repeats.
- Revisit if traffic grows: enabling billing is a settings change, no code change.
- The corpus is embedded offline over two days of quota (`embed` resumes and fails fast
  on the daily limit).

## Past the cap (decided 2026-12-19)
The owner chose the busy message: `EMBED_CAP_POLICY=busy` (default) answers "busy, try
again tomorrow" for new questions once the daily quota is spent; cached and example
questions keep working. `EMBED_CAP_POLICY=bm25` (answer from exact + BM25 only,
Recall@10 0.965 vs 1.000) stays available behind the flag but is not used.
