# eval/

The golden set and retrieval results.

| Path | What |
| --- | --- |
| `golden/questions.yaml` | 50 questions with gold citation IDs and where each label came from |
| `cache/<embedder>.json` | Query embeddings for the golden set, so the eval runs offline (CI) |
| `results/retrieval-<embedder>.json` | Per-question results for every config |
| `results/ablation-<embedder>.md` | The ablation table |
| `baseline/retrieval.json` | Recall@10 the CI gate compares against |

## Labels
Gold labels come from sources only, never from memory:
- **backwards**: the question was written after reading the cited provision, so the
  provision holds the answer by construction. `evidence` quotes the answering words, and
  `tests/test_golden.py` checks each quote is in the gold text.
- **out_of_scope**: no document in the corpus covers the topic; the gold answer is
  abstention.
- **false_premise**: the question states something the cited provision contradicts.

Directors' Rules questions are labelled from the 2014 text as notified (later amendments
not applied). `confirmed: true` marks items the owner has read and agreed with.

Caveat: questions written backwards from a section tend to share its vocabulary, which
flatters keyword search. Conceptual questions are paraphrased in plain language to limit
this, but scores here are an upper bound for real user questions.

## Running
- `make eval`: fetch the reranker (pinned), run every config, write `results/`.
- `make eval-gate`: the CI check. Offline, final config only; fails if Recall@10 drops
  more than 2 points below `baseline/retrieval.json`.
- Embedder: `--embedder gemini:gemini-embedding-001` (needs `GEMINI_API_KEY` in
  `apps/api/.env`) or `--embedder ollama:nomic-embed-text` (local Ollama).

## Gemini free tier
The Gemini embedding API's free tier allows 100 embedded texts a minute and 1,000 a day
(each text counts as one request, even inside a batch). Embedding the 1,437 chunks
therefore takes two days of quota; `embed` keeps finished batches in `partial.npy` and
resumes. It stops with `QuotaExhaustedError` instead of waiting hours.
