Retrieval ablation, embedder `gemini:gemini-embedding-001@768`, 43 answerable questions

| Config | Recall@5 | Recall@10 | MRR | nDCG@10 | p95 ms |
| --- | --- | --- | --- | --- | --- |
| exact | 0.233 | 0.233 | 0.233 | 0.233 | 0 |
| bm25 | 0.814 | 0.884 | 0.685 | 0.716 | 4 |
| dense | 0.977 | 0.988 | 0.977 | 0.960 | 1 |
| bm25+dense | 0.988 | 0.988 | 0.851 | 0.875 | 5 |
| exact+bm25+dense | 0.988 | 0.988 | 0.886 | 0.900 | 4 |
| bm25+dense+rerank | 0.977 | 0.988 | 0.884 | 0.895 | 1928 |
| exact+bm25+rerank | 0.954 | 0.965 | 0.889 | 0.893 | 1635 |
| exact+bm25+dense+rerank@15 | 0.977 | 0.988 | 0.883 | 0.899 | 878 |
| exact+bm25+dense+rerank | 0.977 | 0.988 | 0.895 | 0.903 | 1444 |

By category (exact+bm25+dense+rerank):

| Category | n | Recall@10 | MRR |
| --- | --- | --- | --- |
| conceptual | 15 | 1.000 | 0.833 |
| exact | 10 | 1.000 | 1.000 |
| false_premise | 3 | 1.000 | 1.000 |
| multi_section | 7 | 0.929 | 0.893 |
| procedural | 8 | 1.000 | 0.844 |

Top rerank score separates answerable from out-of-scope questions with AUROC 0.860.
