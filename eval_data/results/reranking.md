# Reranking Comparison

Queries: 50 · Paired queries scored: 40 · Errors: 0

Mean original search time: 21.86 s
Mean additional reranking time: 6.04 s

| Metric | Before | After |
| --- | ---: | ---: |
| hit_rate@1 | 0.725 | 0.825 |
| hit_rate@4 | 0.900 | 0.900 |
| mrr@4 | 0.785 | 0.863 |
| precision@4 | 0.281 | 0.281 |
| recall@4 | 0.833 | 0.833 |
| ndcg@4 | 0.762 | 0.818 |

Both scores use the same successful queries and candidates. Labels are incomplete; unjudged clips are treated as non-relevant.
Reranking time includes model loading and release. It was measured separately from the saved search; answer generation was not rerun.
