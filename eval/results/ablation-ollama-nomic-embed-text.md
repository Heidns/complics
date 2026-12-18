Retrieval ablation, embedder `ollama:nomic-embed-text`, 43 answerable questions

| Config | Recall@5 | Recall@10 | MRR | nDCG@10 | p95 ms |
| --- | --- | --- | --- | --- | --- |
| exact | 0.233 | 0.233 | 0.233 | 0.233 | 0 |
| bm25 | 0.814 | 0.884 | 0.685 | 0.716 | 2 |
| dense | 0.826 | 0.849 | 0.631 | 0.674 | 0 |
| bm25+dense | 0.826 | 0.884 | 0.746 | 0.759 | 2 |
| exact+bm25+dense | 0.872 | 0.930 | 0.815 | 0.823 | 2 |
| bm25+dense+rerank | 0.977 | 1.000 | 0.872 | 0.893 | 1746 |
| exact+bm25+rerank | 0.954 | 0.965 | 0.876 | 0.884 | 1779 |
| exact+bm25+dense+rerank@15 | 0.919 | 0.930 | 0.862 | 0.858 | 791 |
| exact+bm25+dense+rerank | 0.977 | 1.000 | 0.884 | 0.901 | 1620 |

By category (exact+bm25+dense+rerank):

| Category | n | Recall@10 | MRR |
| --- | --- | --- | --- |
| conceptual | 15 | 1.000 | 0.844 |
| exact | 10 | 1.000 | 1.000 |
| false_premise | 3 | 1.000 | 1.000 |
| multi_section | 7 | 1.000 | 0.798 |
| procedural | 8 | 1.000 | 0.844 |

Top rerank score separates answerable from out-of-scope questions with AUROC 0.860.
