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

## Answer eval (Phase 3)

```
cd apps/api
uv run python -m complics_api.evaluation tune-gates        # gate 1 threshold -> eval/baseline/gates.json
uv run python -m complics_api.evaluation answers --judge   # needs GROQ_API_KEY and GEMINI_API_KEY
```

- Runs all 50 golden questions through the real pipeline (retrieval, gates, LLM, sentence
  verifier). Answers are cached in `eval/results/answers-<providers>.json`; a rerun only asks
  for missing questions (Groq's free tier allows 100 requests a day).
- **Citation precision/recall**: cited passages that match a gold section; gold sections
  covered by a citation. **Abstention precision/recall**: out-of-scope questions are the
  positive class. **Held-back rate**: sentences gate 3 withheld for having no valid citation.
- **Judge**: Gemini Flash-Lite answers YES/NO for each (sentence, cited passage) pair. A
  sentence is faithful if any of its cited passages supports it.
- **Hand labels**: `eval/judge/pairs.yaml` holds 30 sampled pairs with `human: null`. Fill
  them in (`yes` / `no`) and rerun with `--judge` to get judge–human agreement.

## Embedder choice (2026-12-19)
Production uses Gemini `gemini-embedding-001` at 768 dimensions (Ollama can't run on the
free host). Both embedders were measured on the same 43 answerable golden questions:

| Embedder | dense alone R@10 / MRR | final pipeline R@10 / MRR |
| --- | --- | --- |
| Ollama nomic-embed-text | 0.849 / 0.631 | 1.000 / 0.883 |
| Gemini gemini-embedding-001 (768) | 0.988 / 0.977 | 0.988 / 0.895 |

The CI gate (`eval/baseline/retrieval.json`) and the gate-1 threshold
(`eval/baseline/gates.json`) are now tuned on the Gemini run. The Ollama files stay for
comparison.
