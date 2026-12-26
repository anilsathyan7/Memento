"""Evaluate the current video-search pipeline against the local query dataset."""

import argparse
from collections import Counter
from datetime import datetime
import gc
import hashlib
from itertools import zip_longest
import json
import logging
from pathlib import Path
import statistics
import time

import pandas as pd
from ranx import Qrels, Run, evaluate
import torch

from config import QWEN_VISION_MODEL
from search_engine import WeMMSearch
from video_answering import QwenVideoAnswerer

logger = logging.getLogger(__name__)
PROJECT = Path(__file__).resolve().parent
DATA = PROJECT / "eval_data"
METRICS = ["hit_rate@1", "hit_rate@4", "mrr@4", "precision@4", "recall@4", "ndcg@4"]


def prepare_labels(engine, judgments: list[dict], sources: list[str]) -> tuple[dict, list[str]]:
    """Map judged source intervals to chunks in the index.

    Args:
        engine: Search engine connected to the evaluation collection.
        judgments: Relevance rows with source-video intervals.
        sources: All source-video paths included in the evaluation.

    Returns:
        Chunk labels for ranx and the indexed video IDs.

    Raises:
        ValueError: If a source, chunk, or positive interval cannot be mapped.
    """
    # 1. Read indexed chunks for the evaluation's source videos.
    source_paths = {str((PROJECT / source).resolve()) for source in sources}
    chunks = []
    video_ids = {}
    offset = None
    while True:
        points, offset = engine.client.scroll(engine.collection, offset=offset, limit=256,
                                              with_payload=True, with_vectors=False)
        for point in points:
            chunk = point.payload or {}
            if not chunk.get("video_path"):
                continue
            source = str((PROJECT / chunk["video_path"]).resolve())
            if source not in source_paths:
                continue
            if chunk.get("split_mode") != "auto":
                raise ValueError(f"The index contains different chunking for {source}")
            if not all(chunk.get(key) is not None for key in ("video_id", "chunk_path", "start", "end")):
                raise ValueError(f"The index has incomplete chunk metadata for {source}")
            if source in video_ids and video_ids[source] != chunk["video_id"]:
                raise ValueError(f"The index contains multiple video IDs for {source}")
            video_ids[source] = chunk["video_id"]
            chunks.append((source, chunk))
        if offset is None:
            break
    missing = source_paths - video_ids.keys()
    if missing:
        raise ValueError(f"The index is missing source videos: {', '.join(sorted(missing))}")

    # 2. Match each positive interval against all overlapping source chunks.
    labels = {}
    for row in judgments:
        if float(row["relevance"]) <= 0:
            continue
        source = str((PROJECT / row["video_path"]).resolve())
        start, end = float(row["start_seconds"]), float(row["end_seconds"])
        # Map the dataset's 1=clear and 2=weak convention to ranx's higher-is-better grades.
        grade = 1 if float(row["relevance"]) == 2 else 2
        matches = {str((PROJECT / chunk["chunk_path"]).resolve()): grade for path, chunk in chunks
                   if path == source and float(chunk["start"]) < end and float(chunk["end"]) > start}
        if not matches:
            raise ValueError(f"No indexed chunk overlaps the positive interval for {row['query_id']}")
        known = labels.setdefault(row["query_id"], {})
        for name, value in matches.items():
            known[name] = max(known.get(name, 0), value)

    # A negative interval labels a chunk only when it covers the whole chunk.
    for row in judgments:
        if float(row["relevance"]) != 0:
            continue
        source = str((PROJECT / row["video_path"]).resolve())
        start, end = float(row["start_seconds"]), float(row["end_seconds"])
        for path, chunk in chunks:
            if path == source and start <= float(chunk["start"]) and float(chunk["end"]) <= end:
                name = str((PROJECT / chunk["chunk_path"]).resolve())
                labels.setdefault(row["query_id"], {}).setdefault(name, 0)
    return labels, list(dict.fromkeys(video_ids.values()))


def score_rankings(labels: dict, rankings: dict) -> dict:
    """Calculate known-positive ranking metrics, preserving result order.

    Args:
        labels: Known-positive chunk paths by query ID.
        rankings: Retrieved chunk paths in displayed order.

    Returns:
        Hit Rate, MRR, Precision, Recall and nDCG for the supplied queries.
    """
    run = {}
    for query_id, paths in rankings.items():
        ordered = list(dict.fromkeys(paths))
        run[query_id] = {path: float(len(ordered) - rank) for rank, path in enumerate(ordered)}
        if not ordered:
            run[query_id] = {f"__no_result__{query_id}": 0.0}
    scores = evaluate(Qrels(labels), Run(run), METRICS, threads=1)
    return {name: float(value) for name, value in scores.items()}


def evaluate_queries(engine, queries: list[dict], labels: dict, video_ids: list[str],
                     answer: bool = False, engine_factory=None) -> dict:
    """Search queries and optionally generate answers, saving each result.

    Args:
        engine: Search engine connected to the evaluation index.
        queries: Query rows, including unjudged cases.
        labels: Known-positive chunk paths for judged queries.
        video_ids: Source-video IDs defining the search scope.
        answer: Generate answers for later review when true.
        engine_factory: Optional factory that opens a fresh engine for each query.

    Returns:
        Known-positive metrics, timings, errors, and per-query results.
    """
    details = []
    for position, query in enumerate(queries, 1):
        query_id = query["query_id"]
        logger.info("Evaluating %s (%d/%d)", query_id, position, len(queries))
        item = {"query_id": query_id, "modalities": query["modalities"]}
        start = time.perf_counter()
        query_start = start
        active_engine = None
        try:
            # 1. Open the engine as the UI does, then retrieve the candidate clips.
            if torch.cuda.is_available():
                torch.cuda.reset_peak_memory_stats()
            active_engine = engine_factory() if engine_factory else engine
            audio = str((PROJECT / query["audio_path"]).resolve()) if query["audio_path"] else None
            text = active_engine._query_text(query["text"] or None, audio)
            image = str((PROJECT / query["image_path"]).resolve()) if query["image_path"] else None
            video = str((PROJECT / query["video_path"]).resolve()) if query["video_path"] else None
            results = active_engine.search(text or None, limit=4, image=image, video=video, video_ids=video_ids)
            item.update(query_text=text, search_seconds=round(time.perf_counter() - start, 3), results=results)
            if torch.cuda.is_available():
                item["search_peak_torch_gpu_bytes"] = torch.cuda.max_memory_allocated()
        except Exception as error:
            logger.exception("Search failed for %s", query_id)
            item.update(search_seconds=round(time.perf_counter() - start, 3), search_error=str(error))
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        else:
            # 2. Generate one answer from the same candidates and release the model.
            if answer:
                start = time.perf_counter()
                answerer = None
                try:
                    if torch.cuda.is_available():
                        torch.cuda.reset_peak_memory_stats()
                    if results:
                        answerer = QwenVideoAnswerer(max_video_resolution=800)
                        result = answerer.answer(results, text or None, image=image, video=video)
                    else:
                        result = {"status": "insufficient_evidence", "answer": "No search results.", "evidence": [], "sources": []}
                    item["answer"] = result
                except Exception as error:
                    logger.exception("Answer generation failed for %s", query_id)
                    item["answer_error"] = str(error)
                finally:
                    if torch.cuda.is_available():
                        item["answer_peak_torch_gpu_bytes"] = torch.cuda.max_memory_allocated()
                    if answerer is not None:
                        answerer.flush()
                    else:
                        gc.collect()
                        if torch.cuda.is_available():
                            torch.cuda.empty_cache()
                    item["answer_seconds"] = round(time.perf_counter() - start, 3)
        finally:
            if engine_factory and active_engine is not None:
                active_engine.close()
            item["total_seconds"] = round(time.perf_counter() - query_start, 3)
        details.append(item)

    # 3. Report known-positive metrics separately from unjudged queries and errors.
    rankings = {item["query_id"]: [str((PROJECT / result["chunk_path"]).resolve())
                                    for result in item["results"]]
                for item in details if "results" in item}
    scored = {query_id: labels[query_id] for query_id in rankings
              if query_id in labels and any(value > 0 for value in labels[query_id].values())}
    scores = score_rankings(scored, {key: rankings[key] for key in scored}) if scored else {}
    search_times = [item["search_seconds"] for item in details if "results" in item]
    answer_times = [item["answer_seconds"] for item in details if "answer" in item]
    total_times = [item["total_seconds"]
                   for item in details if "results" in item and "answer" in item]
    answer_status = Counter(item["answer"].get("status", "unknown") for item in details if "answer" in item)
    return {"queries_attempted": len(queries), "queries_scored": len(scored),
            "excluded_no_positive": len(rankings) - len(scored),
            "search_errors": sum("search_error" in item for item in details),
            "answer_errors": sum("answer_error" in item for item in details),
            "mean_search_seconds": round(sum(search_times) / len(search_times), 3) if search_times else None,
            "mean_answer_seconds": round(sum(answer_times) / len(answer_times), 3) if answer_times else None,
            "mean_total_seconds": round(sum(total_times) / len(total_times), 3) if total_times else None,
            "median_total_seconds": round(statistics.median(total_times), 3) if total_times else None,
            "p95_total_seconds": round(float(pd.Series(total_times).quantile(0.95)), 3) if total_times else None,
            "peak_search_torch_gpu_bytes": max((item.get("search_peak_torch_gpu_bytes", 0) for item in details), default=0),
            "peak_answer_torch_gpu_bytes": max((item.get("answer_peak_torch_gpu_bytes", 0) for item in details), default=0),
            "answer_statuses": dict(answer_status), "metrics": scores, "queries": details}


def known_positive_rank(item: dict, labels: dict):
    """Return the first known-positive rank or explain why it is unavailable."""
    if item.get("search_error"):
        return "Search error"
    known = labels.get(item["query_id"])
    if known is None:
        return "Unjudged"
    if not any(value > 0 for value in known.values()):
        return "No positive label"
    return next((number for number, result in enumerate(item.get("results", []), 1)
                 if known.get(str((PROJECT / result["chunk_path"]).resolve()), 0) > 0), "Not found")


def write_summary(report: dict, labels: dict, path: Path):
    """Write a readable report and the generated answers for review.

    Args:
        report: Evaluation results and per-query outputs.
        labels: Known-positive chunk paths for each query.
        path: New Markdown report path.
    """
    def cell(value):
        return str(value).replace("|", "\\|").replace("\n", " ")

    def seconds(value):
        return f"{value:.2f} s" if isinstance(value, (int, float)) else "—"

    lines = ["# Current Video Search Evaluation", "",
             f"Queries: {report['queries_attempted']} · Draft-positive queries scored: {report['queries_scored']} · "
             f"Queries without a positive label excluded: {report['excluded_no_positive']}", "",
             f"Search errors: {report['search_errors']} · Answer errors: {report['answer_errors']}", "",
             f"Mean search: {seconds(report['mean_search_seconds'])} · Mean answer: {seconds(report['mean_answer_seconds'])} · "
             f"Mean total: {seconds(report['mean_total_seconds'])}", "",
             f"Median total: {seconds(report['median_total_seconds'])} · 95th percentile total: {seconds(report['p95_total_seconds'])}", "",
             f"Peak PyTorch GPU allocation: search {report['peak_search_torch_gpu_bytes'] / 2**30:.2f} GiB · "
             f"answer {report['peak_answer_torch_gpu_bytes'] / 2**30:.2f} GiB", "",
             "**Draft-positive metrics:** " + ", ".join(f"{key}: {value:.3f}" for key, value in report['metrics'].items()), "",
             "These metrics use incomplete draft relevance labels. Unjudged clips are treated as non-relevant, "
             "recall counts matching chunks (including overlaps), and answer correctness has not been scored.", "",
             "Total time includes opening the search engine, transcription, retrieval, answer generation and closing the engine. It excludes UI overhead and indexing.", "",
             "| Query | Inputs | Draft-positive rank | Answer status | Search | Answer |",
             "| --- | --- | --- | --- | ---: | ---: |"]
    
    for item in report["queries"]:
        query_id = item["query_id"]
        match = known_positive_rank(item, labels)
        status = item.get("answer", {}).get("status", "Error" if item.get("answer_error") else "—")
        if item.get("search_error"):
            status = "—"
        lines.append(f"| {cell(query_id)} | {cell(item['modalities'])} | {match} | {cell(status)} | "
                     f"{seconds(item.get('search_seconds'))} | {seconds(item.get('answer_seconds'))} |")
    
    if report.get("answer_model"):
        lines.extend(["", "## Answers", ""])
        for item in report["queries"]:
            lines.extend([f"### {item['query_id']}", "", f"**Query:** {item.get('query_text') or 'Match the attached media.'}", ""])
            answer = item.get("answer", {})
            lines.extend([answer.get("answer") or item.get("answer_error") or item.get("search_error") or "No answer.", ""])
            sources = answer.get("sources", [])
            for evidence in answer.get("evidence", []):
                source_id = evidence.get("source_id")
                source = sources[source_id - 1] if isinstance(source_id, int) and 0 < source_id <= len(sources) else {}
                moment = evidence.get("estimated_time")
                location = f"{moment:.2f} s" if isinstance(moment, (int, float)) else "time unavailable"
                lines.append(f"- {Path(source.get('video_path', 'unknown')).name}, {location}: {evidence.get('explanation', '')}")
            if answer.get("evidence"):
                lines.append("")
    with path.open("x", encoding="utf8") as file:
        file.write("\n".join(lines) + "\n")


def write_results_csv(report: dict, labels: dict, path: Path):
    """Save one compact result row per query for spreadsheet review."""
    rows = []
    for item in report["queries"]:
        result = item.get("answer", {})
        rows.append({"query_id": item["query_id"], "modalities": item["modalities"],
                     "query": item.get("query_text", ""), "draft_positive_rank": known_positive_rank(item, labels),
                     "answer_status": result.get("status", ""), "answer": result.get("answer", ""),
                     "search_seconds": item.get("search_seconds"), "answer_seconds": item.get("answer_seconds"),
                     "error": item.get("search_error") or item.get("answer_error") or ""})
    with path.open("x", encoding="utf8", newline="") as file:
        pd.DataFrame(rows).to_csv(file, index=False)


def run_evaluation(args: argparse.Namespace) -> tuple[dict, Path]:
    """Run the evaluation and save a report without overwriting prior results.

    Args:
        args: Dataset, index and output options from the command line.

    Returns:
        The report and its saved path.
    """
    # 1. Read the clean dataset and group quick tests across source videos.
    queries = pd.read_csv(args.queries, dtype=str, keep_default_na=False).to_dict(orient="records")
    judgments = pd.read_csv(args.qrels, dtype=str, keep_default_na=False).to_dict(orient="records")
    sources = pd.read_csv(args.videos, dtype=str, keep_default_na=False)["video_path"].tolist()
    source_by_query = {row["query_id"]: row["video_path"] for row in judgments if float(row["relevance"]) > 0}
    groups = {source: [] for source in sources}
    unjudged = []

    for query in queries:
        source = source_by_query.get(query["query_id"])
        (groups[source] if source in groups else unjudged).append(query)
    ordered = [item for group in zip_longest(*groups.values()) for item in group if item is not None] + unjudged
    selected = ordered[:args.query_limit] if args.query_limit else ordered
    output = Path(args.output) if args.output else DATA / "results" / f"report_{datetime.now():%Y%m%d_%H%M%S_%f}.json"
    
    if output.suffix.lower() != ".json":
        raise ValueError("Report output must have a .json extension")
    if output.exists():
        raise FileExistsError(f"Report already exists: {output}")
    if output.with_suffix(".md").exists():
        raise FileExistsError(f"Summary already exists: {output.with_suffix('.md')}")
    if output.with_suffix(".csv").exists():
        raise FileExistsError(f"Results CSV already exists: {output.with_suffix('.csv')}")
    
    default_index = Path(args.db_path).resolve() == (DATA / "index").resolve()
    ready = DATA / "index_ready.json"
    if not args.index and default_index:
        if not ready.exists():
            raise ValueError("The evaluation index is not ready; run eval_data/prepare_index.py first")
        prepared = json.loads(ready.read_text(encoding="utf8"))
        if prepared.get("collection") != args.collection_name:
            raise ValueError("The prepared index uses a different collection")
        if prepared.get("settings", {}).get("visual_model") != QWEN_VISION_MODEL:
            raise ValueError("The prepared index uses a different visual model")
        expected_code = hashlib.sha256((PROJECT / "visual_description.py").read_bytes()).hexdigest()
        if prepared.get("settings", {}).get("description_code_sha256") != expected_code:
            raise ValueError("The visual description code changed since the index was prepared")
        
    # 2. Open the separate evaluation index, optionally indexing it from scratch.
    def open_engine():
        return WeMMSearch(db_path=args.db_path, chunks_dir=str(DATA / "clips"), collection_name=args.collection_name)

    engine = open_engine()
    try:
        if args.index:
            if engine.client.count(args.collection_name, exact=True).count:
                raise ValueError("Evaluation collection is not empty; choose a new collection")
            engine.index([str((PROJECT / source).resolve()) for source in sources])
            if default_index:
                ready.write_text(json.dumps({"collection": args.collection_name, "settings": {
                    "visual_model": QWEN_VISION_MODEL,
                    "description_code_sha256": hashlib.sha256((PROJECT / "visual_description.py").read_bytes()).hexdigest(),
                }}) + "\n", encoding="utf8")
        labels, video_ids = prepare_labels(engine, judgments, sources)
    finally:
        engine.close()

    # Match the desktop worker: open and close the engine for each query.
    report = evaluate_queries(None, selected, labels, video_ids, args.answer, open_engine)

    # 3. Save scores and raw results, keeping the scope and label limitations explicit.
    report.update(collection=args.collection_name, chunking="TransNetV2", embedding_model="WeMM 2B",
                  visual_model=QWEN_VISION_MODEL, answer_model=QWEN_VISION_MODEL if args.answer else None,
                  search_mode="hybrid", reranking=False, candidates=4, max_video_resolution=800,
                  qrels_queries=sum(any(value > 0 for value in values.values()) for values in labels.values()),
                  qrels_positive_intervals=sum(float(row["relevance"]) > 0 for row in judgments),
                  qrels_negative_intervals=sum(float(row["relevance"]) == 0 for row in judgments),
                  total_dataset_queries=len(queries),
                  metric_note="Draft relevance labels are incomplete. Unjudged chunks may be relevant; scores are not complete retrieval accuracy. Answer correctness is not scored.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf8") as file:
        json.dump(report, file, indent=2, ensure_ascii=False)
        file.write("\n")
    write_summary(report, labels, output.with_suffix(".md"))
    write_results_csv(report, labels, output.with_suffix(".csv"))
    return report, output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queries", default=str(DATA / "queries.csv"), help="Query CSV")
    parser.add_argument("--qrels", default=str(DATA / "qrels.csv"), help="Relevance interval CSV")
    parser.add_argument("--videos", default=str(DATA / "videos.csv"), help="Source video CSV")
    parser.add_argument("--db-path", default=str(DATA / "index"), help="Evaluation database directory")
    parser.add_argument("--collection-name", default="evaluation_4b", help="Evaluation collection name")
    parser.add_argument("--index", action="store_true", help="Index source videos in an empty collection")
    parser.add_argument("--query-limit", type=int, default=0, help="Maximum queries; 0 runs all")
    parser.add_argument("--answer", action="store_true", help="Generate answers for review")
    parser.add_argument("--output", help="New report JSON path")
    args = parser.parse_args()
    if args.query_limit < 0:
        parser.error("--query-limit cannot be negative")
    logging.basicConfig(level=logging.INFO)
    result, report_path = run_evaluation(args)
    print(json.dumps({key: result[key] for key in ("queries_attempted", "queries_scored", "excluded_no_positive",
                                                   "search_errors", "answer_errors", "mean_search_seconds",
                                                   "mean_answer_seconds", "mean_total_seconds", "answer_statuses", "metrics")}, indent=2))
    print(f"Report: {report_path}")
    if result["search_errors"] or result["answer_errors"]:
        raise SystemExit(1)
