# CLAUDE.md

Rules for working on CompliCS v2. The full plan is in `CompliCS_v2_HANDOFF.md` and the
plan doc it links to.

## Process
- Build in phases 0 to 5. Wait for the owner's approval before starting each phase.
  Don't dump all the code at once.
- One branch and one pull request per phase. CI must be green before merge.
  Push early and often.
- Don't reuse v1 numbers (tests, eval scores, chunk counts). Re-measure everything.
- The owner isn't a legal expert. Eval gold labels must come from sources (questions
  written backwards from a section, MCA/ICSI FAQs that name their section), never from
  memory.

## Code
- No LangChain or LlamaIndex. Plain, typed Python steps.
- Python 3.12, uv. Runtime deps in `[project]`, tooling in dependency groups
  (`dev`, `ingest`, `eval`) so the production image stays lean.
- pyright strict, ruff. Every check in `make lint` and `make test` must pass.
- Frontend: pnpm, strict TypeScript, ESLint, Vitest.
- No vector DB (see `docs/adr/0001-no-vector-db.md`).
- LLM provider order comes from `LLM_PROVIDERS`. All providers go through one
  OpenAI-compatible client.
- Never commit `.env` or secrets.

## Commands
- `make lint`, `make test`, `make dev` from the repo root.
- Without make: `cd apps/api && uv run pytest`, `cd apps/web && pnpm test`.
