# CompliCS

Cited answers on Indian company law: the Companies Act, 2013, the LLP Act, 2008 and the
Companies (Appointment and Qualification of Directors) Rules, 2014. Every sentence
carries a citation to the section it comes from. A sentence without a valid citation is
never shown. When the law it holds doesn't answer the question, CompliCS gives no answer
instead of guessing.

**Live site: [complics.pages.dev](https://complics.pages.dev)**

> **Not legal advice.** CompliCS explains the text of the law and can be wrong or out of
> date.

![CompliCS demo: browsing the index of the law, following a sentence back to its clause, then opening a saved answer and the rule it cites](docs/demo.gif)

*Shows saved example answers from the evaluation run. Live answers take longer.*

| Light | Dark |
| --- | --- |
| ![Landing page, light theme](docs/screenshots/landing-light.png) | ![Landing page, dark theme](docs/screenshots/landing-dark.png) |
| ![Workspace, light theme](docs/screenshots/chat-light.png) | ![Workspace, dark theme](docs/screenshots/chat-dark.png) |

## What you can do on the site

- **Browse the law:** the landing page draws all 633 sections and rules as one index. Pick
  one to start a question about it.
- **Trace a sentence:** choose a sentence of a saved answer to see the closest wording in the
  section it cites.
- **Ask in the workspace:** each answer has numbered citations, and the sources pane shows the
  passages with links to India Code.
- **Take it with you:** copying an answer copies its citations and links too.
- **See what is out of scope:** GST, income tax, labour law, trademarks, stamp duty and
  foreign investment questions get no answer.

## How it works

```mermaid
flowchart TD
  Q[Question] --> A[Query analyser<br/>section, rule, form refs]
  A --> X[Exact match]
  A --> B[BM25<br/>SQLite FTS5]
  A --> D[Dense<br/>Gemini embeddings, NumPy cosine]
  X --> F[Weighted RRF fusion]
  B --> F
  D --> F
  F --> R[Cross-encoder rerank<br/>int8 ONNX, top 30]
  R --> G1{Gate 1<br/>top score ≥ threshold?}
  G1 -- no --> AB[Abstain, no LLM call]
  G1 -- yes --> P[Numbered passages + prompt<br/>temperature 0]
  P --> LLM[Groq → Gemini fallback<br/>OpenAI-compatible client]
  LLM --> G2{Gate 2<br/>INSUFFICIENT_CONTEXT?}
  G2 -- yes --> AB
  G2 -- no --> G3[Gate 3: per-sentence<br/>citation check while streaming]
  G3 --> S[SSE: sources → verified sentences → done]
```

- **Retrieval:**
  - Exact references, BM25 and dense vectors are fused with RRF, then reranked by a
    cross-encoder.
  - There is no vector database; the 1,437 × 768 matrix fits in memory
    ([ADR 0001](docs/adr/0001-no-vector-db.md)).
- **Generation:**
  - One OpenAI-compatible client tries the providers in `LLM_PROVIDERS` order.
  - Three abstention gates decide when not to answer.
  - Sentences are released only after their citations check out against the passages
    the model was given.
- **Free-tier design:**
  - Repeated and example questions reuse cached query embeddings
    ([ADR 0003](docs/adr/0003-query-embeddings-free-tier-cap.md)).
  - The landing page and the example answers are static, so they work while the API
    wakes up.

## Benchmarks

All figures come from files committed in `eval/results/`, measured on the 50-question
golden set (43 answerable, 7 out of scope). The gold labels were written from the
sources and are still awaiting the owner's confirmation (`eval/golden/questions.yaml`).

### Retrieval ablation (43 answerable questions)

| Config | Recall@10 | MRR | nDCG@10 | p95 ms |
| --- | --- | --- | --- | --- |
| BM25 only | 0.884 | 0.685 | 0.716 | 4 |
| Dense only (Gemini) | 0.988 | 0.977 | 0.960 | 1 |
| Exact + BM25 + dense (RRF) | 0.988 | 0.886 | 0.900 | 4 |
| Exact + BM25 + rerank (no dense) | 0.965 | 0.889 | 0.893 | 1,635 |
| **Exact + BM25 + dense + rerank (served)** | **0.988** | **0.895** | **0.903** | 1,444 |
| Same with Ollama nomic-embed-text | 1.000 | 0.883 | 0.896 | 1,209 |

Source files are `eval/results/ablation-gemini-gemini-embedding-001-768.md` and
`ablation-ollama-nomic-embed-text.md`. The p95 column is rerank time on a laptop CPU.
The top rerank score separates answerable from out-of-scope questions with an AUROC of
0.860.

### Answers (50 questions, Groq `qwen/qwen3.8-27b`)

| Metric | Value |
| --- | --- |
| Citation precision / recall | 0.864 / 0.965 |
| Abstention precision / recall (out of scope = positive) | 1.00 / 1.00 (7 of 7, no false refusals) |
| False-premise questions answered with the premise corrected | 3 of 3 |
| Sentences held back by the citation check | 0% |
| Time to first sentence, p50 / p95 | 1.80 s / 2.28 s |
| Total time, p50 / p95 | 2.00 s / 2.51 s |
| Tokens per LLM call | 1,781 |
| Sentences an LLM judge rated as supported by their citation | 91.5% (165 sentences) |

- **Source:** `eval/results/answers-…-metrics.json`.
- **Retrieval in this run:** it used Ollama embeddings; production uses Gemini.
- **The judge:** Gemini Flash-Lite. Its agreement with human labels is pending the 30
  hand labels in `eval/judge/pairs.yaml`.

### Memory (container, 512 MB limit, 10 concurrent requests)

See [`eval/results/memory-ci.md`](eval/results/memory-ci.md) for the CI run.

## Known limitations
- **Each question stands alone.** Follow-ups don't see earlier turns, so name the Act
  and section in a follow-up. Using earlier turns would cost an extra LLM call per
  question against Groq's 100 free answers a day (owner's decision, 2026-12-19). The
  per-tab session id only groups a tab's questions in logs and traces.
- **The Directors' Rules are the 2014 text.** Later amendments are not applied.
  Schedules I and III of the Companies Act are excluded (forms and tables that don't
  parse reliably).
- **New questions stop at the free embedding cap.** Past about 1,000 new questions a day,
  the site shows a "busy, try again tomorrow" message. Repeated and example questions
  keep working (ADR 0003).
- **Small evaluation set.** 50 questions, with labels not yet confirmed by a person.
  A perfect score on 7 out-of-scope questions is not a guarantee.
- **The first visit after a quiet spell is slow.** The free API host sleeps; the site
  says so and serves the example answers meanwhile.
- **Live answers are slower than the evaluation timings.** Those were measured on a laptop.
  On Render's small free CPU, reranking 30 passages takes most of the time. The count stays
  at 30 to keep retrieval quality (owner's decision, 2026-12-23).
- **Not legal advice.**

## Layout

| Path | What |
| --- | --- |
| `apps/api` | FastAPI backend (Python 3.12, uv): ingest, retrieval, generation, eval |
| `apps/web` | Vite + React + TypeScript + Tailwind frontend (pnpm) |
| `data/` | Source registry, parsed law, embeddings; raw files and the built index are git-ignored |
| `eval/` | Golden set, caches, results, judge labels |
| `scripts/` | Builds the example answers and the law index for the site; memory tests |
| `docs/` | ADRs, [deployment guide](docs/deploy.md), screenshots |

## Develop

Needs uv, Node 22+ and pnpm (`corepack enable pnpm`). Keys go in `apps/api/.env` (see
`.env.example`), which is never committed.

```sh
make install
make dev        # API on :8000, web on :5173 (proxies /api)
make lint
make test
make eval-gate  # offline retrieval gate
cd apps/web && pnpm e2e   # Playwright smoke + axe (mocked API)
```

After re-parsing the Acts, run `python scripts/build_law_index.py` to refresh the landing
page's index (`apps/web/public/law-index.json`).

## Deploy
Render (API) and Cloudflare Pages (web), both on free plans. See
[docs/deploy.md](docs/deploy.md) and the step-by-step
[accounts checklist](docs/accounts-checklist.md).
