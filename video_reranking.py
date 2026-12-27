"""Rerank retrieved video clips before answer generation."""

import gc

import torch
from sentence_transformers import CrossEncoder

from config import HF_HUB_OFFLINE


def rerank_candidates(query: str, candidates: list[dict], *, image: str = None,
                      video: str = None) -> list[dict]:
    """Order retrieved clips by their relevance to the query.

    Args:
        query: Search text, including any transcribed speech.
        candidates: Retrieved clips with paths and supporting text.
        image: Optional query image path.
        video: Optional query video path.

    Returns:
        Candidates ordered by reranker score.
    """
    query_input = {key: value for key, value in (("text", query), ("image", image), ("video", video)) if value}
    documents = [{"video": item["chunk_path"], "text": " ".join(
        item.get(key) or "" for key in ("description", "transcript", "subtitles"))} for item in candidates]
    model = CrossEncoder("Qwen/Qwen3-VL-Reranker-2B", device="cuda" if torch.cuda.is_available() else "cpu",
                         model_kwargs={"dtype": torch.bfloat16 if torch.cuda.is_available() else torch.float32},
                         local_files_only=HF_HUB_OFFLINE)
    try:
        scores = model.predict([(query_input, document) for document in documents], batch_size=1,
                               prompt="Retrieve video clips relevant to the user's query.", show_progress_bar=False)
        ranked = [{**candidate, "rerank_score": float(score)} for candidate, score in zip(candidates, scores)]
        return sorted(ranked, key=lambda item: item["rerank_score"], reverse=True)
    finally:
        del model
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
