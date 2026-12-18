"""Cross-encoder reranker: ms-marco MiniLM-L-6, int8 ONNX, at most 2 runs at once.

The model files are pinned by revision and SHA-256 and downloaded once into models/
(gitignored) by `python -m complics_api.retrieval fetch-models`.
"""

from __future__ import annotations

import hashlib
import os
import threading
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from complics_api.ingest.paths import ROOT

MODELS = ROOT / "models"
REPO = "cross-encoder/ms-marco-MiniLM-L6-v2"
REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"


@dataclass(frozen=True)
class ModelFile:
    remote: str
    local: str
    sha256: str


FILES = (
    ModelFile(
        "onnx/model_quint8_avx2.onnx",
        "model_quint8_avx2.onnx",
        "c80a8b34256ea453093d612e3ac48d3d965a0c0a48c7906709af8b8e28461bf9",
    ),
    ModelFile(
        "tokenizer.json",
        "tokenizer.json",
        "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
    ),
)
# Memory: attention activations grow with batch x heads x seq_len^2. Scoring 30
# passages of up to 512 tokens in one run peaked at about 1.4 GB with 10 concurrent
# questions, so passages are scored in small batches, one run at a time.
MAX_CONCURRENT = int(os.environ.get("RERANK_MAX_CONCURRENT", "1"))
BATCH = int(os.environ.get("RERANK_BATCH", "4"))
MAX_TOKENS = 512


def model_dir() -> Path:
    return MODELS / REPO.replace("/", "--") / REVISION[:12]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch_models() -> Path:
    directory = model_dir()
    directory.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        target = directory / f.local
        if not target.exists():
            url = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{f.remote}"
            with urllib.request.urlopen(url, timeout=300) as resp:
                target.write_bytes(resp.read())
        got = sha256_file(target)
        if f.sha256 and got != f.sha256:
            target.unlink()
            msg = f"{f.local}: sha256 {got} does not match the pinned {f.sha256}"
            raise ValueError(msg)
        print(f"{f.local}: {target.stat().st_size:,} bytes, sha256 {got}")
    return directory


class Reranker:
    def __init__(self, directory: Path | None = None) -> None:
        import importlib

        from tokenizers import Tokenizer

        ort: Any = importlib.import_module("onnxruntime")  # no type stubs

        directory = directory or model_dir()
        options: Any = ort.SessionOptions()
        options.intra_op_num_threads = int(os.environ.get("RERANK_THREADS", "2"))
        options.enable_cpu_mem_arena = False  # return activation memory after each run
        self.session: Any = ort.InferenceSession(
            str(directory / FILES[0].local), options, providers=["CPUExecutionProvider"]
        )
        self.input_names: set[str] = {str(i.name) for i in self.session.get_inputs()}
        self.tokenizer: Any = Tokenizer.from_file(str(directory / FILES[1].local))
        self.tokenizer.enable_truncation(MAX_TOKENS)
        self.tokenizer.enable_padding()
        self.slots = threading.Semaphore(MAX_CONCURRENT)

    def score(self, query: str, passages: list[str]) -> list[float]:
        if not passages:
            return []
        # Similar lengths share a batch, so padding stays small.
        order = sorted(range(len(passages)), key=lambda i: len(passages[i]))
        scores = [0.0] * len(passages)
        for start in range(0, len(order), BATCH):
            idx = order[start : start + BATCH]
            enc = self.tokenizer.encode_batch([(query, passages[i]) for i in idx])
            feeds = {
                "input_ids": np.array([e.ids for e in enc], dtype=np.int64),
                "attention_mask": np.array([e.attention_mask for e in enc], dtype=np.int64),
                "token_type_ids": np.array([e.type_ids for e in enc], dtype=np.int64),
            }
            feeds = {k: v for k, v in feeds.items() if k in self.input_names}
            with self.slots:
                outputs: list[Any] = self.session.run(None, feeds)
            logits = np.asarray(outputs[0], dtype=np.float32).reshape(len(idx), -1)
            for i, x in zip(idx, logits[:, 0], strict=True):
                scores[i] = float(x)
        return scores
