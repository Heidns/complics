"""Per-stage memory profile of the API process (no Docker): RSS after imports, after
loading, and peak over 3 rounds of 10 concurrent questions (fake LLM, cached query
embeddings). Run from apps/api: uv run python ../../scripts/memprofile.py
"""
import asyncio, os, sys, threading, time
os.environ.update(LLM_PROVIDERS="fake", EMBEDDER="none", EMBEDDINGS_NAME="gemini:gemini-embedding-001@768")
import psutil, yaml
proc = psutil.Process()
peak = [0]
def sampler():
    while True:
        peak[0] = max(peak[0], proc.memory_info().rss); time.sleep(0.01)
threading.Thread(target=sampler, daemon=True).start()
mb = lambda b: f"{b/2**20:.0f} MB"
def stage(name):
    time.sleep(0.05); print(f"{name:32s} rss {mb(proc.memory_info().rss):>7s}  peak {mb(peak[0]):>7s}", flush=True)
stage("python start")
import complics_api.main as m  # noqa: E402
from complics_api.ingest.paths import ROOT  # noqa: E402
stage("imports")
s = m.build_state()
stage("index+embeddings+reranker loaded")
qs = [q["question"] for q in yaml.safe_load(open(str(ROOT / "eval/golden/questions.yaml"), encoding="utf-8"))["questions"]]
async def one(q):
    async for _ in s.answerer.events(q): pass
async def main():
    for r in range(3):
        await asyncio.gather(*(one(qs[(r*10+i) % len(qs)]) for i in range(10)))
        stage(f"after round {r+1} (10 concurrent)")
t=time.time(); asyncio.run(main()); print(f"30 questions in {time.time()-t:.1f}s")
