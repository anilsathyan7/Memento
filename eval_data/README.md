# Video Search Evaluation

This folder keeps the current evaluation dataset, index and results together. Paths in the CSV files are relative to the project root.

- `videos.csv`: the five full source videos in `videos/`.
- `queries.csv`: 50 text, image, video and spoken-audio queries, including confirmed no-match flags.
- `assets/`: the images, clips and audio used as query inputs.
- `qrels.csv`: draft relevant source-video intervals, independent of chunking.
- `review/`: notes and evidence for uncertain relevance judgments.
- `review/assistant_sampled_judgments.csv`: assistant judgments based on sampled candidate frames; contact sheets are in `review/evidence/assistant_sheets/`.
- `clips/` and `index/`: the prepared evaluation clips and search index.
- `results/`: completed Markdown, CSV and JSON reports; `progress/` contains index preparation data.

The Markdown and JSON reports include Hit Rate@1, Hit Rate@4, MRR@4, Precision@4, Recall@4 and nDCG@4, calculated using ranx.

The qrels currently contain 94 relevant intervals across 45 queries and 27 explicitly non-relevant intervals. A `1` label means relevant, with the review notes identifying cases confirmed as clearly relevant; `2` indicates weak relevance. Twenty-six additional labels were assigned by the assistant from four sampled frames per clip and remain candidates for human review. For nDCG, the evaluator gives label `1` more credit than label `2`; older `1` labels were not all reviewed for strength and are provisionally treated as clear. Other retrieval metrics treat both as relevant. The user confirmed five no-match queries for the source videos; their retrieved clips are marked non-relevant. Other omitted intervals remain unjudged. Boundaries are approximate and other relevant moments may exist. Many image and video inputs were extracted from the same footage as their intended match, making them easier than independent references.

## Prepare and run

From the project root, with the `vidsearch` environment active and a compatible CUDA GPU available:

```bash
# Run all 50 queries against the prepared index, including answer generation.
HF_HUB_OFFLINE=0 python video_evaluation.py --answer
```

The evaluator creates a new timestamped report under `results/`. If preparation needs to be resumed, run `HF_HUB_OFFLINE=0 python -m eval_data.prepare_index` first.

Preparation saves each description and each indexed batch. It uses the prior `evaluation_auto_2b` index only for its initial source snapshot; afterward the new clips and snapshot live in this folder. Clips are hard-linked when possible, so removing the old clip paths does not remove these copies. The new index reuses the unchanged WeMM video, subtitle and speech vectors and regenerates visual descriptions and their text vectors with the current app models.

Descriptions are generated in batches of up to two using the app's model, prompt and frame sampling. The app describes one clip at a time, so minor generation differences are possible. The checkpoint records the batch size for each completed description.

The evaluator marks a chunk relevant when it overlaps a relevant interval. It marks a chunk non-relevant only when an explicitly negative interval covers the whole chunk. The ranking library treats unlabelled results as non-relevant for its calculations, even though they are unjudged, so the scores are **not complete retrieval accuracy**. Recall counts matching chunks, including overlaps, rather than distinct events. Answer correctness is not scored automatically. Review additional candidates and provide reference answers before drawing final accuracy conclusions.

Each query opens and closes its own search engine, matching the desktop worker. Total time includes engine startup, transcription, retrieval, answer generation and engine cleanup; it excludes UI overhead and indexing.

