"""Update comparison scores using the current manually reviewed judgments."""

import hashlib
import json
from pathlib import Path

import pandas as pd

from search_engine import WeMMSearch
from video_evaluation import prepare_labels, score_rankings

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "eval_data"


def cited_positive(answer: dict, labels: dict) -> bool:
    """Check whether an answer cites a chunk with a known positive label."""
    sources = answer.get("sources", [])
    for evidence in answer.get("evidence", []):
        source_id = evidence.get("source_id")
        if isinstance(source_id, int) and 1 <= source_id <= len(sources):
            path = str((ROOT / sources[source_id - 1]["chunk_path"]).resolve())
            if labels.get(path, 0) > 0:
                return True
    return False


def main():
    """Score saved rankings and citations without rerunning the models."""
    # 1. Map reviewed source intervals to chunks in the existing evaluation index.
    qrels_path = DATA / "qrels.csv"
    judgments = pd.read_csv(qrels_path, dtype=str, keep_default_na=False).to_dict(orient="records")
    videos = pd.read_csv(DATA / "videos.csv", dtype=str, keep_default_na=False)["video_path"].tolist()
    engine = WeMMSearch(db_path=str(DATA / "index"), chunks_dir=str(DATA / "clips"), collection_name="evaluation_4b")
    try:
        labels, _ = prepare_labels(engine, judgments, videos)
    finally:
        engine.close()

    # 2. Score both saved rankings and count answers citing a known-positive chunk.
    baseline = json.loads((DATA / "results/current_pipeline.json").read_text())
    reranked = json.loads((DATA / "results/reranking.json").read_text())
    answers = json.loads((DATA / "results/reranked_answers.json").read_text())
    originals = {row["query_id"]: row for row in baseline["queries"] if "results" in row and "answer" in row}
    rerank_rows = {row["query_id"]: row for row in reranked["queries"] if "results" in row}
    answer_rows = {row["query_id"]: row for row in answers["answers"] if "answer" in row}
    ids = [key for key in originals if key in rerank_rows and key in answer_rows and
           any(value > 0 for value in labels.get(key, {}).values())]
    scored_labels = {key: labels[key] for key in ids}

    def rankings(rows):
        return {key: [str((ROOT / item["chunk_path"]).resolve()) for item in rows[key]["results"]] for key in ids}

    before = score_rankings(scored_labels, rankings(originals))
    after = score_rankings(scored_labels, rankings(rerank_rows))
    before_cited = sum(cited_positive(originals[key]["answer"], labels[key]) for key in ids)
    after_cited = sum(cited_positive(answer_rows[key]["answer"], labels[key]) for key in ids)
    queries = pd.read_csv(DATA / "queries.csv", dtype=str, keep_default_na=False)
    no_match = queries.loc[queries["no_match"] == "true", "query_id"].tolist()
    before_abstained = sum(originals[key]["answer"]["status"] == "insufficient_evidence" for key in no_match)
    after_abstained = sum(answer_rows[key]["answer"]["status"] == "insufficient_evidence" for key in no_match)
    report = {"qrels_sha256": hashlib.sha256(qrels_path.read_bytes()).hexdigest(), "queries_scored": len(ids),
              "before": before, "after": after, "before_cited_positive": before_cited,
              "after_cited_positive": after_cited, "no_match_queries": len(no_match),
              "before_no_match_abstained": before_abstained, "after_no_match_abstained": after_abstained}

    # 3. Save a separate reviewed summary; retain the original experiment reports.
    output = DATA / "results/reviewed_metrics.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    lines = ["# Reviewed Comparison", "", f"Positively judged queries: {len(ids)}", "",
             "| Measure | Original order | Reranked order |", "| --- | ---: | ---: |"]
    lines.extend(f"| {key} | {before[key]:.3f} | {after[key]:.3f} |" for key in before)
    lines.extend([f"| Known-positive chunk cited | {before_cited}/{len(ids)} | {after_cited}/{len(ids)} |",
                  f"| No-match queries with insufficient evidence | {before_abstained}/{len(no_match)} | {after_abstained}/{len(no_match)} |", "",
                  "nDCG gives more credit to clear matches (dataset label 1) than weak matches (label 2). "
                  "Older label 1 judgments were not all assessed for strength and are provisionally treated as clear. "
                  "Other metrics count both as relevant. Judgments are incomplete, and answer correctness is not scored. "
                  "No-match judgments reflect the user's confirmation for the five source videos."])
    output.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
