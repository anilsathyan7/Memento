# Reviewed Comparison

Positively judged queries: 45

| Measure | Original order | Reranked order |
| --- | ---: | ---: |
| hit_rate@1 | 0.867 | 0.933 |
| hit_rate@4 | 1.000 | 1.000 |
| mrr@4 | 0.922 | 0.961 |
| precision@4 | 0.533 | 0.533 |
| recall@4 | 0.868 | 0.868 |
| ndcg@4 | 0.816 | 0.853 |
| Known-positive chunk cited | 44/45 | 43/45 |
| No-match queries with insufficient evidence | 5/5 | 4/5 |

nDCG gives more credit to clear matches (dataset label 1) than weak matches (label 2). Older label 1 judgments were not all assessed for strength and are provisionally treated as clear. Other metrics count both as relevant. Judgments are incomplete, and answer correctness is not scored. No-match judgments reflect the user's confirmation for the five source videos.
