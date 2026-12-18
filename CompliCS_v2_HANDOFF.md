# CompliCS v2: handoff for a local Claude Code session

Written 2026-12-18. Read this first, then the plan doc:
https://claude.ai/artifact/Dw4dGXbnLFAUH7WHiVHqCU ("CompliCS v2: architecture and build plan").

## Context
- CompliCS is a legal-compliance RAG assistant for Indian corporate law (Companies Act 2013, LLP Act 2008, Rules), with section-level citations and strict abstention.
- v1 (local Ollama + ChromaDB + LangChain) was lost. v2 is a from-scratch rebuild for a free public deployment and an AI-engineering portfolio.
- Do not reuse any v1 numbers (tests, eval scores, chunk counts). Re-measure everything.
- The owner is not a legal expert. Gold labels in the eval set must come from sources (questions written backwards from a section, MCA/ICSI FAQs that name their section), never from memory.

## Working rules
- Build in phases 0 to 5. Wait for the owner's approval before starting each phase. Do not dump all the code at once.
- One branch and one pull request per phase. CI must be green before merge. Push early and often.
- No LangChain or LlamaIndex. Plain, typed Python steps.

## Approved decisions
1. Stack as in the plan doc: Python 3.12, FastAPI, uv; SQLite FTS5 (BM25) + NumPy exact cosine, prebuilt index baked into the image (no vector DB); exact-identifier lookup channel + weighted RRF; local ONNX cross-encoder (MiniLM-L-6 class, int8, max 2 concurrent); Gemini embedding API in production (no local embedding model in the deployed container); Groq first, Gemini Flash fallback, Ollama in local mode, all through one OpenAI-compatible client; Vite + React + TS + Tailwind on Cloudflare Pages; Langfuse + structlog.
2. Extra notes approved:
   - PyMuPDF and the ingestion/eval tooling go in separate `uv` dependency groups, so the production Docker image stays lean.
   - The LLM provider order is set by an env var (e.g. `LLM_PROVIDERS=groq,gemini`), so Gemini Flash can become primary.
   - In Phase 3, re-check Groq's current free-tier TPM/RPD for the chosen model (about 4.4k tokens per query can hit an 8K TPM cap).
3. Starting corpus: Companies Act 2013, LLP Act 2008, Companies (Appointment and Qualification of Directors) Rules 2014, plus a hand-written forms registry (YAML, about 8 forms). Check India Code's section-wise HTML for the Acts first.
4. Backend host: Render free tier first. Keep the Dockerfile portable to Cloud Run.
5. Repo: `Heidns/complics`, public.
6. Deadlines tab: out until after Phase 5.
7. Streaming: Gate 3 runs per sentence. Buffer tokens to a sentence end, verify citations, send only verified sentences. The semantic faithfulness judge runs only in the eval harness.
8. Memory: CI runs the container with a 512 MB limit and 10 concurrent requests; fail if peak memory exceeds 400 MB.

## Still open
- Source files: v1 PDFs, or fresh copies from India Code / MCA? (Needed for Phase 1, not Phase 0.)

## Phase 0 scope (repo setup)
- Monorepo: `apps/api` (uv, FastAPI with `/health`, ruff, pyright, pytest), `apps/web` (Vite React TS, pnpm, ESLint, Vitest), `data/`, `eval/`, `docs/adr/`.
- `uv` dependency groups: default (runtime API), `ingest`, `eval`, `dev`.
- `.github/workflows/ci.yml`: backend lint, types, tests; frontend lint, test, build.
- `Makefile` with `dev`, `test`, `lint`, `ingest`, `eval`.
- `docs/adr/0001-no-vector-db.md`, a `README.md` stub, a `CLAUDE.md` with these rules, and `.gitignore` (keep `.env` out).
- Exit check: CI green on the skeleton; branch protection on `main`.
