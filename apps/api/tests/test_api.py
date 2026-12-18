"""API end to end with the fake LLM provider and BM25 + exact retrieval (no network)."""

import json

import pytest
from fastapi.testclient import TestClient

from complics_api.ingest.paths import BUILD


@pytest.fixture(scope="module")
def client(monkeypatch_module: pytest.MonkeyPatch):
    if not (BUILD / "index.sqlite").exists():
        from complics_api.ingest.index import build_index

        build_index()
    monkeypatch_module.setenv("LLM_PROVIDERS", "fake")
    monkeypatch_module.setenv("EMBEDDER", "none")
    monkeypatch_module.setenv("RATE_PER_MIN", "1000")
    monkeypatch_module.setenv("RATE_BURST", "1000")
    from complics_api.main import app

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
