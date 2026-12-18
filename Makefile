# Run from the repo root. On Windows use Git Bash with make installed,
# or run the commands inside each target directly.
.PHONY: dev dev-api dev-web install test test-api test-web lint lint-api lint-web ingest ingest-check index eval eval-gate

PNPM ?= pnpm

install:
	cd apps/api && uv sync --all-groups
	cd apps/web && $(PNPM) install

dev:
	$(MAKE) -j2 dev-api dev-web

dev-api:
	cd apps/api && uv run uvicorn complics_api.main:app --reload --port 8000

dev-web:
	cd apps/web && $(PNPM) dev

test: test-api test-web

test-api:
	cd apps/api && uv run pytest

test-web:
	cd apps/web && $(PNPM) test

lint: lint-api lint-web

lint-api:
	cd apps/api && uv run ruff check . && uv run ruff format --check . && uv run pyright

lint-web:
	cd apps/web && $(PNPM) lint && $(PNPM) typecheck

# Fetch sources (network), parse to data/parsed + data/parse_baseline.json, build the index.
ingest:
	cd apps/api && uv run --all-groups python -m complics_api.ingest all

# Re-parse the downloaded sources and fail if the output differs from the baseline.
ingest-check:
	cd apps/api && uv run --all-groups python -m complics_api.ingest check

index:
	cd apps/api && uv run python -m complics_api.ingest index

eval:
	cd apps/api && uv run --all-groups python -m complics_api.retrieval fetch-models
	cd apps/api && uv run --all-groups python -m complics_api.evaluation retrieval

eval-gate:
	cd apps/api && uv run --all-groups python -m complics_api.evaluation gate
