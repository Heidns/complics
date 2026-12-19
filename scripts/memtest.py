"""Memory test: 10 concurrent questions against the container, then read peak memory.

Usage: python scripts/memtest.py <container-name> [base-url]
The container runs under a hard 512 MB limit (an OOM kill fails the requests). This
script fails (exit 1) if the server process's peak resident memory (VmHWM of PID 1)
exceeds 400 MB. It also prints the cgroup's memory.peak, which additionally counts
reclaimable page cache (the image files read from disk) and so varies by runner:
333-417 MB across the first five CI runs while the process itself was ~250 MB.
LLM_PROVIDERS=fake, so this measures our process, not the remote LLM.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

LIMIT_MB = 400
CONCURRENCY = 10
ROUNDS = 3


def post(base: str, question: str) -> tuple[int, float]:
    start = time.perf_counter()
    req = urllib.request.Request(
        f"{base}/query",
        data=json.dumps({"question": question}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:  # noqa: S310
        resp.read()
        return resp.status, time.perf_counter() - start


def main() -> int:
    container = sys.argv[1]
    base = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8000"
    for _ in range(90):
        try:
            urllib.request.urlopen(f"{base}/health", timeout=2)  # noqa: S310
            break
        except OSError:
            time.sleep(1)
    golden = yaml.safe_load(Path("eval/golden/questions.yaml").read_text(encoding="utf-8"))
    questions = [q["question"] for q in golden["questions"]]
    latencies: list[float] = []
    with ThreadPoolExecutor(CONCURRENCY) as pool:
        for r in range(ROUNDS):
            batch = [questions[(r * CONCURRENCY + i) % len(questions)] for i in range(CONCURRENCY)]
            for status, seconds in pool.map(lambda q: post(base, q), batch):
                assert status == 200, status
                latencies.append(seconds)
    def read(path: str) -> str:
        return subprocess.run(
            ["docker", "exec", container, "cat", path], capture_output=True, text=True, check=True
        ).stdout

    status = dict(
        line.split(":", 1) for line in read("/proc/1/status").splitlines() if ":" in line
    )
    hwm_mb = int(status["VmHWM"].split()[0]) / 1024
    rss_mb = int(status["VmRSS"].split()[0]) / 1024
    cgroup_peak_mb = int(read("/sys/fs/cgroup/memory.peak")) / 2**20
    stat = dict(line.split() for line in read("/sys/fs/cgroup/memory.stat").splitlines())
    latencies.sort()
    print(f"requests: {len(latencies)} at concurrency {CONCURRENCY}, all 200")
    print(f"latency p50 {latencies[len(latencies) // 2]:.2f}s, "
          f"p95 {latencies[int(0.95 * (len(latencies) - 1))]:.2f}s")
    print(f"server process peak RSS (VmHWM): {hwm_mb:.0f} MB (limit {LIMIT_MB} MB); now {rss_mb:.0f} MB")
    print(f"cgroup memory.peak incl. page cache: {cgroup_peak_mb:.0f} MB (hard limit 512 MB); "
          f"now anon {int(stat['anon']) / 2**20:.0f} MB, file cache {int(stat['file']) / 2**20:.0f} MB")
    peak_mb = hwm_mb
    return 0 if peak_mb <= LIMIT_MB else 1


if __name__ == "__main__":
    raise SystemExit(main())
