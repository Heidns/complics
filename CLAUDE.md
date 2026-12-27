# CLAUDE.md

Rules for working on CompliCS v2. The full plan is in the
[plan doc](https://claude.ai/artifact/Dw4dGXbnLFAUH7WHiVHqCU).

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

## Decisions in force (owner)
- Query embeddings: Gemini `gemini-embedding-001` @768; past the free daily cap show the
  "busy" message (`EMBED_CAP_POLICY=busy`, ADR 0003). The `bm25` policy stays behind the flag.
- Each question is answered on its own (no chat history to the LLM). The UI says so.
- Groq cost per query is reported as unknown (no official per-model price found); tokens are
  reported instead.
- Defaults: 5 questions/min per IP (burst 3), 150 LLM answers/day across providers.

## Measuring
- Report only numbers from committed runs in `eval/results/` (or a linked CI run).
- The CI retrieval gate baseline is `eval/baseline/retrieval.json`; gate 1's threshold is
  `eval/baseline/gates.json` (re-tune with `evaluation tune-gates` after retrieval changes).
- Groq's free tier is 100 requests/day: answer-eval runs are cached per question; use
  `--fresh` only on purpose.
- The container must stay at or under 400 MB at 10 concurrent requests (CI `memory` job).

## Deploy
- API on Render from `render.yaml`; web on Cloudflare Pages from `apps/web` (`VITE_API_URL`).
  See `docs/deploy.md`. Secrets live only in Render, Pages and GitHub Actions secrets.
- After a new answer-eval run, rebuild the saved example answers with
  `scripts/build_example_answers.py`.

## Commands
- `make lint`, `make test`, `make dev` from the repo root.
- Without make: `cd apps/api && uv run pytest`, `cd apps/web && pnpm test`.
- Browser checks: `cd apps/web && pnpm build && pnpm e2e` (Playwright + axe, mocked API).
- Evals (from `apps/api`): `uv run python -m complics_api.evaluation retrieval|gate|tune-gates|answers`.
