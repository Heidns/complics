# CompliCS API. Build from the repository root:
#   docker build -f apps/api/Dockerfile -t complics-api .
# The index, embeddings, reranker and gate thresholds are baked in; nothing is
# downloaded at start-up.

FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never COMPLICS_ROOT=/srv
WORKDIR /srv/apps/api
COPY apps/api/pyproject.toml apps/api/uv.lock apps/api/README.md ./
RUN uv sync --locked --no-default-groups --group ingest --no-install-project
COPY apps/api/src ./src
RUN uv sync --locked --no-default-groups --group ingest --no-editable
COPY data/manifest.yaml data/forms.yaml /srv/data/
COPY data/parsed /srv/data/parsed
RUN mkdir -p /srv/models && .venv/bin/python -m complics_api.ingest index \
 && .venv/bin/python -m complics_api.retrieval fetch-models
# Runtime environment: production dependencies only.
RUN rm -rf .venv && uv sync --locked --no-default-groups --no-editable

FROM python:3.12-slim
RUN useradd --create-home --uid 10001 app
ENV COMPLICS_ROOT=/srv PATH=/srv/apps/api/.venv/bin:$PATH PYTHONUNBUFFERED=1 \
    RERANK_THREADS=1 RERANK_MAX_CONCURRENT=1 MALLOC_ARENA_MAX=2 PORT=8000 \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 RAYON_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
WORKDIR /srv/apps/api
COPY --from=build /srv/apps/api/.venv ./.venv
COPY --from=build /srv/data/build /srv/data/build
COPY --from=build /srv/models /srv/models
COPY data/embeddings /srv/data/embeddings
COPY data/examples /srv/data/examples
COPY eval/baseline /srv/eval/baseline
COPY eval/cache /srv/eval/cache
USER app
EXPOSE 8000
# exec: uvicorn is PID 1, so it gets signals and its peak RSS is /proc/1/status VmHWM.
CMD ["sh", "-c", "exec uvicorn complics_api.main:app --host 0.0.0.0 --port ${PORT} --workers 1"]
