# Container memory (CI `memory` job)

Setup:
- The API image runs under `docker run --memory 512m`, on GitHub's `ubuntu-latest` runner.
- It uses `LLM_PROVIDERS=fake`, so the remote LLM is not measured.
- It loads the Gemini 1,437 × 768 embedding matrix with cached query vectors.
- It uses the real int8 cross-encoder.
- Load: 3 rounds of 10 concurrent `/query` requests from the golden set (`scripts/memtest.py`).
- The job fails if either peak is over 400 MB.

Runs with native libraries pinned to one thread (current image):

| CI run | Server peak RSS (VmHWM) | Container peak (cgroup memory.peak) | Requests | Latency p50 / p95 |
| --- | --- | --- | --- | --- |
| [50469708505](https://github.com/Heidns/complics/actions/runs/50469708505) | 363 MB | 314 MB | 30/30 OK | 15.5 s / 16.3 s |
| [50470020239](https://github.com/Heidns/complics/actions/runs/50470020239) | 365 MB | 316 MB | 30/30 OK | 17.1 s / 18.1 s |

Earlier runs measured only the container peak, before the thread pinning. They ranged
from 333 to 417 MB; the 417 MB run, on main, failed the gate.

The latency here is for 10 simultaneous requests on a shared CI runner. Reranking runs
one batch at a time to bound memory, so requests in a burst queue behind each other. A
single question's latency is in the answer eval: 2.0 s p50 for the total answer.
