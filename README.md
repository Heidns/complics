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

## Known limitations
- **Each question stands alone.** Follow-ups don't see earlier turns; name the Act and
  section in a follow-up. Using earlier turns would cost an extra LLM call per question
  against Groq's 100 free answers a day (owner's decision, 2026-12-19). The per-tab
  session id only groups a tab's questions in logs and traces.
- **Directors' Rules are the 2014 text.** Later amendments are not applied.
- **New questions stop at the free embedding cap.** Past about 1,000 new questions a day,
  the site shows a "busy, try again tomorrow" message; repeated and example questions keep
  working (ADR 0003).
- **Not legal advice.** Answers explain the text of the law and can be wrong or out of date.
