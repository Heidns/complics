"""FastAPI application: /query, /query/stream (SSE), /health, /stats, /version."""

from __future__ import annotations

import json
import os
import time
import uuid
from collections.abc import AsyncGenerator, AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import structlog
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from complics_api import __version__
from complics_api.generation.answer import Answerer, Event, Gates
from complics_api.generation.llm import LLMClient, providers_from_env
from complics_api.ingest.paths import BUILD, EMBEDDINGS, ROOT
from complics_api.retrieval.embed import Embedder, Vector, make_embedder, slug
from complics_api.retrieval.pipeline import Retriever
from complics_api.retrieval.rerank import Reranker
from complics_api.retrieval.store import IndexStore
from complics_api.service.embedcache import EmbeddingCache
from complics_api.service.limits import DailyBudget, TokenBucket
from complics_api.service.logging import configure
from complics_api.service.tracing import Tracer
from complics_api.settings import load_env_file

log = structlog.get_logger()
MAX_QUESTION_CHARS = 1000


@dataclass
class State:
    store: IndexStore
    answerer: Answerer
    llm: LLMClient
    cache: EmbeddingCache
    bucket: TokenBucket
    budget: DailyBudget
    tracer: Tracer
    embedder_name: str | None
    started: float
    answered: int = 0
    abstained: int = 0


def build_state() -> State:
    load_env_file()
    configure(os.environ.get("LOG_LEVEL", "INFO"))
    index = Path(os.environ.get("INDEX_PATH", str(BUILD / "index.sqlite")))
    spec = os.environ.get("EMBEDDER", "gemini:gemini-embedding-001")
    # The document embeddings must come from the same model as the query embeddings.
    embeddings_name = os.environ.get("EMBEDDINGS_NAME") or (
        make_embedder_name(spec) if spec != "none" else None
    )
    emb_dir = EMBEDDINGS / slug(embeddings_name) if embeddings_name else None
    if emb_dir is not None and not (emb_dir / "chunks.npy").exists():
        log.warning("embeddings_missing", directory=str(emb_dir))
        emb_dir = None
    store = IndexStore(index, emb_dir)
    embedder: Embedder | None = None
    if emb_dir is not None and spec != "none":
        try:
            embedder = make_embedder(spec)
        except RuntimeError as err:
            log.warning("embedder_unavailable", error=str(err))
    cache_files = (
        [ROOT / "eval" / "cache" / f"{slug(embeddings_name)}.json"]
        if (emb_dir is not None and embeddings_name)
        else []
    )
    cache = EmbeddingCache(
        embedder,
        seed_files=[],
        query_cache_files=cache_files,
        on_unavailable=os.environ.get("EMBED_CAP_POLICY", "busy"),
    )
    llm = LLMClient(providers_from_env())

    async def embed(question: str) -> Vector | None:
        return await cache.embed(question) if store.embeddings is not None else None

    answerer = Answerer(Retriever(store, Reranker()), llm, embed, Gates.load())
    return State(
        store=store,
        answerer=answerer,
        llm=llm,
        cache=cache,
        bucket=TokenBucket(
            float(os.environ.get("RATE_PER_MIN", "5")), int(os.environ.get("RATE_BURST", "3"))
        ),
        budget=DailyBudget(int(os.environ.get("LLM_DAILY_BUDGET", "150"))),
        tracer=Tracer(),
        embedder_name=embeddings_name if store.embeddings is not None else None,
        started=time.time(),
    )


def make_embedder_name(spec: str) -> str:
    """The embedder's name without constructing it (no API key needed)."""
    provider, _, model = spec.partition(":")
    if provider == "gemini":
        return f"gemini:{model}@{os.environ.get('GEMINI_EMBED_DIM', '768')}"
    return spec


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    app.state.s = build_state()
    log.info("startup", chunks=len(app.state.s.store.chunks), embedder=app.state.s.embedder_name)
    yield
    await app.state.s.llm.aclose()


app = FastAPI(title="CompliCS API", version=__version__, lifespan=lifespan)
# Only the frontend's origin may call the API from a browser (comma-separated list).
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        o.strip()
        for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",")
        if o.strip()
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Session-Id", "X-Request-Id"],
    expose_headers=["X-Request-Id", "Retry-After"],
)
EXAMPLES = ROOT / "data" / "examples" / "questions.json"


@app.middleware("http")
async def request_id(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
    structlog.contextvars.bind_contextvars(request_id=rid)
    start = time.perf_counter()
    try:
        response = await call_next(request)
    finally:
        structlog.contextvars.unbind_contextvars("request_id")
    response.headers["x-request-id"] = rid
    log.info(
        "request",
        request_id=rid,
        path=request.url.path,
        status=response.status_code,
        ms=round((time.perf_counter() - start) * 1000, 1),
    )
    return response


class Health(BaseModel):
    status: Literal["ok"]
    version: str


class QueryIn(BaseModel):
    question: str = Field(min_length=3, max_length=MAX_QUESTION_CHARS)
    # Per-browser-tab id. It groups a tab's questions in logs and traces; each
    # question is still answered on its own (no chat history is sent to the LLM).
    session_id: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9-]+$")


@app.get("/health")
def health() -> Health:
    """Liveness check. Does not touch the index or any provider."""
    return Health(status="ok", version=__version__)


def _state(request: Request) -> State:
    return request.app.state.s


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "?")


def _admit(request: Request) -> State:
    s = _state(request)
    ok, wait = s.bucket.allow(_client_ip(request))
    if not ok:
        raise HTTPException(
            429, "Too many questions; please wait a moment.", {"Retry-After": f"{wait:.0f}"}
        )
    if s.budget.remaining() <= 0:
        raise HTTPException(
            503, "CompliCS has used today's free answer budget. Please try again tomorrow."
        )
    return s


async def _run(s: State, question: str) -> AsyncIterator[Event]:
    events = s.answerer.events(question)
    async for event in events:
        if event.kind == "done":
            if event.data.get("provider"):
                s.budget.take()
            if event.data["abstained"]:
                s.abstained += 1
            else:
                s.answered += 1
        yield event


@app.post("/query")
async def query(body: QueryIn, request: Request) -> dict[str, Any]:
    s = _admit(request)
    structlog.contextvars.bind_contextvars(session_id=body.session_id)
    result: dict[str, Any] = {"sentences": []}
    async for event in _run(s, body.question):
        if event.kind == "sources":
            result |= event.data
        elif event.kind == "sentence":
            result["sentences"].append(event.data)
        else:
            result["done"] = event.data
    result["answer"] = " ".join(x["text"] for x in result["sentences"])
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
    await s.tracer.send(s.llm.client, rid, body.question, _trace_view(result))
    return result


@app.post("/query/stream")
async def query_stream(body: QueryIn, request: Request) -> StreamingResponse:
    s = _admit(request)
    log.info("question", session_id=body.session_id, chars=len(body.question))

    async def gen() -> AsyncIterator[str]:
        collected: dict[str, Any] = {"sentences": []}
        async for event in _run(s, body.question):
            if event.kind == "sentence":
                collected["sentences"].append(event.data)
            elif event.kind == "sources":
                collected |= event.data
            else:
                collected["done"] = event.data
            yield f"event: {event.kind}\ndata: {json.dumps(event.data)}\n\n"
        collected["answer"] = " ".join(x["text"] for x in collected["sentences"])
        rid = uuid.uuid4().hex[:16]
        await s.tracer.send(s.llm.client, rid, body.question, _trace_view(collected))

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _trace_view(result: dict[str, Any]) -> dict[str, Any]:
    return {
        "answer": result.get("answer", ""),
        "done": result.get("done", {}),
        "top_rerank_score": result.get("top_rerank_score"),
        "passage_ids": [p["chunk_id"] for p in result.get("passages", [])],
    }


@app.get("/examples")
def examples(request: Request) -> dict[str, list[str]]:
    """Example questions whose query embedding is cached (they never use the quota)."""
    s = _state(request)
    data: dict[str, Any] = json.loads(EXAMPLES.read_text(encoding="utf-8"))
    questions: list[str] = data["questions"]
    if s.store.embeddings is not None and s.cache.embedder is not None:
        questions = [q for q in questions if s.cache.cached(q)]
    return {"questions": questions}


@app.get("/stats")
def stats(request: Request) -> dict[str, Any]:
    s = _state(request)
    docs = [
        {"doc_id": r[0], "title": r[1], "short_title": r[2], "law_as_of": r[3]}
        for r in s.store.con.execute("SELECT doc_id, title, short_title, law_as_of FROM documents")
    ]
    return {
        "documents": docs,
        "chunks": len(s.store.chunks),
        "citable_nodes": len(s.store.node_ids),
        "law_as_of": s.store.con.execute(
            "SELECT value FROM meta WHERE key = 'law_as_of'"
        ).fetchone()[0],
        "answered_since_start": s.answered,
        "abstained_since_start": s.abstained,
        "llm_budget_remaining_today": s.budget.remaining(),
        "embedding_cache": {
            "hits": s.cache.hits,
            "misses": s.cache.misses,
            "quota_or_errors": s.cache.quota_hits,
        },
        "uptime_s": round(time.time() - s.started),
    }


@app.get("/version")
def version(request: Request) -> dict[str, Any]:
    s = _state(request)
    inputs = s.store.con.execute("SELECT value FROM meta WHERE key = 'inputs_sha256'").fetchone()
    return {
        "version": __version__,
        "git_sha": os.environ.get("GIT_SHA") or os.environ.get("RENDER_GIT_COMMIT", "dev"),
        "index_inputs_sha256": inputs[0] if inputs else None,
        "embedder": s.embedder_name,
        "llm_providers": [p.name for p in s.llm.providers],
        "rerank_threshold": s.answerer.gates.rerank_threshold,
    }
