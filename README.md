# CompliCS

A compliance assistant for Indian corporate law (Companies Act 2013, LLP Act 2008 and
their Rules). It answers with section-level citations and declines to answer when
the sources don't support an answer.

> Status: v2 rebuild in progress (Phase 0, repo skeleton). Not legal advice.

## Layout

| Path | What |
| --- | --- |
| `apps/api` | FastAPI backend (Python 3.12, uv) |
| `apps/web` | Vite + React + TypeScript + Tailwind frontend (pnpm) |
| `data/` | Source registry; raw files and built index are git-ignored |
| `eval/` | Eval set and harness |
| `docs/adr/` | Architecture decision records |

## Develop

Needs uv, Node 22+ and pnpm (`corepack enable pnpm`).

```sh
make install
make dev     # API on :8000, web on :5173 (proxies /api)
make lint
make test
```
