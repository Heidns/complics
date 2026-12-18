"""Embedders behind one interface.

Production: the Gemini embedding API (only the query is embedded per request, so no model
sits in RAM). Local mode and evaluation without a key: Ollama on this machine. Both are
plain HTTP calls with the standard library.

Select with EMBEDDER, e.g. `gemini:gemini-embedding-001` or `ollama:nomic-embed-text`.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import numpy.typing as npt

Vector = npt.NDArray[np.float32]
DEFAULT_EMBEDDER = "ollama:nomic-embed-text"


class Embedder(Protocol):
    name: str

    def embed_documents(self, texts: list[str]) -> list[Vector]: ...

    def embed_query(self, text: str) -> Vector: ...


MAX_RETRY_WAIT = 120.0


class QuotaExhaustedError(RuntimeError):
    """The provider's quota will not reset soon (e.g. the free tier's daily limit)."""


def _post(
    url: str, body: dict[str, Any], headers: dict[str, str], timeout: float = 120
) -> dict[str, Any]:
    data = json.dumps(body).encode()
    for attempt in range(5):
        req = urllib.request.Request(  # noqa: S310 (fixed https/http endpoints below)
            url, data=data, headers={"Content-Type": "application/json", **headers}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
                return json.loads(resp.read())
        except urllib.error.HTTPError as err:
            if err.code in {429, 500, 502, 503} and attempt < 4:
                delay = _retry_delay(err, default=2**attempt * 5)
                if delay > MAX_RETRY_WAIT:
                    # A daily quota: waiting hours in-process looks like a hang.
                    msg = f"quota exhausted; the API asks to retry in {delay / 3600:.1f} h"
                    raise QuotaExhaustedError(msg) from err
                time.sleep(delay)
                continue
            raise
    msg = "unreachable"
    raise RuntimeError(msg)


def _retry_delay(err: urllib.error.HTTPError, default: float) -> float:
    """Seconds to wait: Gemini puts a retryDelay like "41s" in the error details."""
    try:
        details = json.loads(err.read()).get("error", {}).get("details", [])
    except (ValueError, OSError):
        return default
    for d in details:
        delay = str(d.get("retryDelay", ""))
        if delay.endswith("s"):
            return float(delay[:-1]) + 1
    return default


class OllamaEmbedder:
    """nomic-embed-text wants task prefixes; other Ollama models get the text as is."""

    def __init__(self, model: str, host: str | None = None) -> None:
        self.model = model
        self.name = f"ollama:{model}"
        self.host = (host or os.environ.get("OLLAMA_HOST") or "http://localhost:11434").rstrip("/")
        self.prefix = model.startswith("nomic-embed-text")

    def _embed(self, texts: list[str]) -> list[Vector]:
        out = _post(f"{self.host}/api/embed", {"model": self.model, "input": texts}, {})
        return [np.asarray(v, dtype=np.float32) for v in out["embeddings"]]

    def embed_documents(self, texts: list[str]) -> list[Vector]:
        pre = "search_document: " if self.prefix else ""
        return self._embed([pre + t for t in texts])

    def embed_query(self, text: str) -> Vector:
        pre = "search_query: " if self.prefix else ""
        return self._embed([pre + text])[0]


class GeminiEmbedder:
    """Gemini embedding API (batchEmbedContents) with retrieval task types.

    Needs GEMINI_API_KEY. Output is truncated to GEMINI_EMBED_DIM (default 768) dimensions.
    """

    URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:batchEmbedContents"

    def __init__(self, model: str, api_key: str | None = None, dim: int | None = None) -> None:
        key = api_key or os.environ.get("GEMINI_API_KEY")
        if not key:
            msg = "GEMINI_API_KEY is not set"
            raise RuntimeError(msg)
        self.key = key
        self.model = model
        self.dim = dim or int(os.environ.get("GEMINI_EMBED_DIM", "768"))
        self.name = f"gemini:{model}@{self.dim}"
        self.rpm = int(os.environ.get("GEMINI_EMBED_RPM", "90"))
        self.sent: list[tuple[float, int]] = []

    def _throttle(self, n: int) -> None:
        """Free tier counts each text as a request: stay under GEMINI_EMBED_RPM per minute."""
        now = time.monotonic()
        self.sent = [(t, k) for t, k in self.sent if now - t < 60]
        while self.sent and sum(k for _, k in self.sent) + n > self.rpm:
            time.sleep(max(0.5, 60 - (now - self.sent[0][0])))
            now = time.monotonic()
            self.sent = [(t, k) for t, k in self.sent if now - t < 60]
        self.sent.append((now, n))

    def _embed(self, texts: list[str], task: str) -> list[Vector]:
        self._throttle(len(texts))
        requests = [
            {
                "model": f"models/{self.model}",
                "content": {"parts": [{"text": t}]},
                "taskType": task,
                "outputDimensionality": self.dim,
            }
            for t in texts
        ]
        out = _post(
            self.URL.format(model=self.model), {"requests": requests}, {"x-goog-api-key": self.key}
        )
        return [np.asarray(e["values"], dtype=np.float32) for e in out["embeddings"]]

    def embed_documents(self, texts: list[str]) -> list[Vector]:
        return self._embed(texts, "RETRIEVAL_DOCUMENT")

    def embed_query(self, text: str) -> Vector:
        return self._embed([text], "RETRIEVAL_QUERY")[0]


def make_embedder(spec: str | None = None) -> Embedder:
    spec = spec or os.environ.get("EMBEDDER") or DEFAULT_EMBEDDER
    provider, _, model = spec.partition(":")
    if provider == "ollama":
        return OllamaEmbedder(model)
    if provider == "gemini":
        return GeminiEmbedder(model)
    msg = f"unknown embedder {spec!r}; use ollama:<model> or gemini:<model>"
    raise ValueError(msg)


def slug(name: str) -> str:
    return name.replace(":", "-").replace("@", "-").replace("/", "-")


class QueryCache:
    """Query embeddings saved to a JSON file, so the eval runs offline and deterministically.

    `embedder` may be None (CI): then a missing query is an error, not a network call.
    """

    def __init__(self, path: Path, name: str, embedder: Embedder | None) -> None:
        self.path = path
        self.name = name
        self.embedder = embedder
        self.data: dict[str, list[float]] = (
            json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        )
        self.dirty = False

    @staticmethod
    def key(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()[:16]

    def embed_query(self, text: str) -> Vector:
        k = self.key(text)
        if k not in self.data:
            if self.embedder is None:
                msg = f"query not in {self.path.name} and no embedder available: {text[:60]!r}"
                raise KeyError(msg)
            self.data[k] = [round(float(x), 6) for x in self.embedder.embed_query(text)]
            self.dirty = True
        return np.asarray(self.data[k], dtype=np.float32)

    def save(self) -> None:
        if self.dirty:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.data, sort_keys=True), encoding="utf-8")
            self.dirty = False
