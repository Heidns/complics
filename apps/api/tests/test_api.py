"""API end to end with the fake LLM provider and BM25 + exact retrieval (no network)."""

import json
import re

import pytest
from fastapi.testclient import TestClient

from complics_api.ingest.paths import BUILD

WORD = re.compile(r"[a-z0-9]+")
STOP = {"what", "does", "say", "about", "under", "the", "is", "on", "a", "of", "to", "for"}


class LexicalReranker:
    """Offline stand-in for the ONNX cross-encoder (which CI's test job doesn't have).

    Score = share of the question's content words found in the passage, scaled to the
    real model's range and cubed so partial overlap stays low: none -> -8, half -> -6,
    all -> +8. Deterministic and fast.
    """

    def __init__(self, directory: object = None) -> None:
        pass

    def score(self, query: str, passages: list[str]) -> list[float]:
        terms = {w for w in WORD.findall(query.lower()) if w not in STOP}
        out: list[float] = []
        for text in passages:
            words = set(WORD.findall(text.lower()))
            share = len(terms & words) / len(terms) if terms else 0.0
            out.append(16 * share**3 - 8)
        return out


@pytest.fixture(scope="module")
def client(monkeypatch_module: pytest.MonkeyPatch):
    if not (BUILD / "index.sqlite").exists():
        from complics_api.ingest.index import build_index

        build_index()
    monkeypatch_module.setenv("LLM_PROVIDERS", "fake")
    monkeypatch_module.setenv("EMBEDDER", "none")
    monkeypatch_module.setenv("RATE_PER_MIN", "1000")
    monkeypatch_module.setenv("RATE_BURST", "1000")
    import complics_api.main as main

    monkeypatch_module.setattr(main, "Reranker", LexicalReranker)
    app = main.app

    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def monkeypatch_module():
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()


def test_query_answers_with_verified_citations(client: TestClient) -> None:
    r = client.post("/query", json={"question": "What does section 164 say about directors?"})
    body = r.json()
    assert r.status_code == 200
    assert body["passages"][0]["chunk_id"].startswith("CA2013:s164")
    assert not body["done"]["abstained"]
    assert body["done"]["citations"] == [1]
    assert all(s["citations"] for s in body["sentences"])


def test_stream_sends_sources_first_then_sentences_then_done(client: TestClient) -> None:
    kinds: list[str] = []
    with client.stream("POST", "/query/stream", json={"question": "Quorum under section 174"}) as r:
        for line in r.iter_lines():
            if line.startswith("event:"):
                kinds.append(line.split(":", 1)[1].strip())
    assert kinds[0] == "sources"
    assert kinds[-1] == "done"
    assert set(kinds[1:-1]) == {"sentence"}


def test_unrelated_question_abstains_without_llm(client: TestClient) -> None:
    body = client.post(
        "/query", json={"question": "What is the GST rate on restaurant food?"}
    ).json()
    assert body["done"]["abstained"]
    assert body["done"]["abstain_reason"] == "low_retrieval_score"
    assert body["done"]["provider"] is None


def test_input_cap(client: TestClient) -> None:
    assert client.post("/query", json={"question": "x" * 1001}).status_code == 422


def test_stats_and_version(client: TestClient) -> None:
    stats = client.get("/stats").json()
    assert stats["chunks"] > 1000
    assert stats["law_as_of"]
    version = client.get("/version").json()
    assert version["llm_providers"] == ["fake"]
    assert json.dumps(version)


def test_examples_and_passage_citations(client: TestClient) -> None:
    examples = client.get("/examples").json()["questions"]
    assert len(examples) >= 3
    body = client.post("/query", json={"question": examples[1], "session_id": "tab-123"}).json()
    first = body["passages"][0]
    assert first["citation"].startswith(("Companies Act, 2013, ", "LLP Act, 2008, "))
    assert first["source_url"].startswith("https://indiacode.gov.in/")


def test_cors_allows_only_the_configured_origin(client: TestClient) -> None:
    ok = client.options(
        "/query",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
    )
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    bad = client.options(
        "/query",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in bad.headers


def test_session_id_is_validated(client: TestClient) -> None:
    r = client.post("/query", json={"question": "quorum section 174", "session_id": "a b<"})
    assert r.status_code == 422
