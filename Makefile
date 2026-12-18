# Run from the repo root. On Windows use Git Bash with make installed,
# or run the commands inside each target directly.
.PHONY: dev dev-api dev-web install test test-api test-web lint lint-api lint-web ingest eval

PNPM ?= pnpm

install:
	cd apps/api && uv sync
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

ingest:
	@echo "ingest: arrives in Phase 1" && exit 1

eval:
	@echo "eval: arrives in Phase 2" && exit 1
