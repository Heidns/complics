# Deploying CompliCS

Two free services:
- The **API** (FastAPI in Docker) runs on **Render**, from `render.yaml`.
- The **web app** (static Vite build) runs on **Cloudflare Pages**, from `apps/web`.

Neither needs a credit card for the free plans as of this writing; check each provider's
current free-tier terms before you start.

```mermaid
flowchart LR
  U[Browser] -->|static files, saved example answers| P[Cloudflare Pages<br/>apps/web/dist]
  U -->|/version, /stats, /query/stream SSE| R[Render free web service<br/>Docker, 512 MB]
  R -->|chat completions| G[Groq]
  R -->|fallback chat + query embeddings| M[Gemini API]
  R -. optional traces .-> L[Langfuse]
  GH[GitHub Actions] -->|CI, nightly eval, monthly source check| Repo[(Heidns/complics)]
  Repo -->|auto-deploy main| R
  Repo -->|auto-build main| P
```

## Settings at a glance

| Where | Name | Value |
| --- | --- | --- |
| Render (secret) | `GROQ_API_KEY` | your Groq key |
| Render (secret) | `GEMINI_API_KEY` | your Gemini key |
| Render (secret) | `CORS_ORIGINS` | the Pages URL, e.g. `https://complics.pages.dev` (no trailing slash) |
| Render (optional secret) | `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | from Langfuse, or leave empty |
| Render (set by `render.yaml`) | `LLM_PROVIDERS`, `EMBEDDER`, `EMBED_CAP_POLICY=busy`, limits | no action |
| Cloudflare Pages | `VITE_API_URL` | the Render URL, e.g. `https://complics-api.onrender.com` (no trailing slash) |
| Cloudflare Pages | `NODE_VERSION` | `22` |
| Cloudflare Pages | `PNPM_VERSION` | `10.34.10` |
| GitHub Actions secrets | `GROQ_API_KEY`, `GEMINI_API_KEY` | same keys; only the nightly answer eval uses them |

The frontend variable is `VITE_API_URL` (read in `apps/web/src/lib/api.ts`).

## Order
1. Render first, so you know the API URL.
2. Cloudflare Pages second, with `VITE_API_URL` set to the API URL.
3. Back in Render, set `CORS_ORIGINS` to the Pages URL.

## Security headers
`apps/web/public/_headers` sets a Content-Security-Policy whose `connect-src` allows
`https://*.onrender.com`. If the API moves to another domain, add it there.

## Cold starts and keep-warm
Render's free plan stops the service after about 15 minutes without traffic. The next
visit waits for it to start, which can take up to a minute. The site handles this:
- It shows "Waking the server" while it pings `/version`. It doesn't ping `/health`, because
  the EasyPrivacy ad-block list blocks `onrender.com/health`.
- The landing-page numbers and the six example answers come from a static file
  (`apps/web/public/example-answers.json`), so they work while the API sleeps.

No keep-warm ping is set up. A ping every 10 minutes would keep the service awake, but it
uses free instance hours around the clock. Check Render's current free-tier hours first,
and prefer an external uptime monitor over a GitHub Actions schedule, which can run late.

To refresh the saved answers after a new answer-eval run, run this from `apps/api`:
`uv run python ../../scripts/build_example_answers.py`

## Workflows
- `ci.yml` runs on every push and PR:
  - **api:** lint, types, tests, and the retrieval gate.
  - **web:** lint, tests, build, and the Playwright + axe checks.
  - **memory:** the container must stay at or under 400 MB at 10 concurrent requests.
- `nightly-eval.yml` runs the offline retrieval gate every night. It then re-scores the
  cached answer eval and runs the judge, but only when the two API-key secrets exist;
  otherwise it skips that part with a notice.
- `source-check.yml` runs monthly. It re-downloads the Acts from India Code. If anything
  changed, it opens a PR that says whether the committed embeddings still match and
  whether the retrieval gate passes. It needs the GitHub setting "Allow GitHub Actions to
  create and approve pull requests".
