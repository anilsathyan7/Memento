"""Prepare the evaluation index with the app's current visual model.

Reuse the previous run's scene clips, speech, subtitles, and WeMM vectors.
Save descriptions as they are generated so an interrupted run can resume.
"""

import hashlib
import json
import logging
import os
from pathlib import Path
import shutil
import time

import pandas as pd
from qdrant_client import QdrantClient, models
import torch
from transformers.video_utils import load_video

from config import QWEN_VISION_MODEL
from multimodal_embedding import WeMMEmbedder
from visual_description import VisualDescriber

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "eval_data"
PROGRESS = DATA / "progress"
OLD_DB = ROOT / "output/evaluation/qdrant"
SOURCE_DB = PROGRESS / "source_index"
INDEX_DB = DATA / "index"
CLIPS = DATA / "clips"
DESCRIPTIONS = PROGRESS / "descriptions.jsonl"
MANIFEST = PROGRESS / "source.json"
READY = DATA / "index_ready.json"
OLD_COLLECTION = "evaluation_auto_2b"
SOURCE_COLLECTION = "source"
COLLECTION = "evaluation_4b"
VECTOR_NAMES = ("video", "description_vector", "transcript_vector", "subtitles_vector")
MODEL_ID = "tencent/WeMM-Embedding-2B"
BATCH_SIZE = 2


def read_points(client, collection, *, vectors=False):
    """Read all points in one collection."""
    points, offset = [], None
    while True:
        page, offset = client.scroll(collection, offset=offset, limit=128,
                                     with_payload=True, with_vectors=vectors)
        points.extend(page)
        if offset is None:
            return points


def settings():
    """Identify the model and description code used for the checkpoint."""
    config = Path(QWEN_VISION_MODEL) / "config.json"
    return {"visual_model": QWEN_VISION_MODEL,
            "visual_model_config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
            "description_code_sha256": hashlib.sha256((ROOT / "visual_description.py").read_bytes()).hexdigest(),
            "embedding_model": MODEL_ID, "thinking": False}


def snapshot_source():
    """Copy source points and hard-link clips into the new dataset."""
    PROGRESS.mkdir(parents=True, exist_ok=True)
    if MANIFEST.exists():
        data = json.loads(MANIFEST.read_text(encoding="utf8"))
        if data["settings"] != settings():
            raise ValueError("Model or description code changed since preparation started")
        return data

    sources = {str((ROOT / p).resolve()) for p in pd.read_csv(DATA / "videos.csv")["video_path"]}
    source = QdrantClient(path=str(OLD_DB))
    target = QdrantClient(path=str(SOURCE_DB))
    try:
        old_config = source.get_collection(OLD_COLLECTION).config
        expected = {"embedding_model": "2b", "model_id": MODEL_ID}
        if old_config.metadata != expected:
            raise ValueError("The existing index does not use the expected embedding model")
        if not target.collection_exists(SOURCE_COLLECTION):
            target.create_collection(SOURCE_COLLECTION, vectors_config=old_config.params.vectors, metadata=expected)
        source_points = [p for p in read_points(source, OLD_COLLECTION, vectors=True)
                         if str(Path(p.payload["video_path"]).resolve()) in sources]
        if {str(Path(p.payload["video_path"]).resolve()) for p in source_points} != sources:
            raise ValueError("The source index does not cover all evaluation videos")
        batch = []
        for point in source_points:
            payload = dict(point.payload)
            if (payload.get("split_mode"), payload.get("chunk_duration"), payload.get("overlap")) != ("auto", 30, 2):
                raise ValueError("The source clips use different chunking settings")
            old_clip = Path(payload["chunk_path"])
            new_clip = CLIPS / payload["video_id"] / f"{point.id}{old_clip.suffix}"
            new_clip.parent.mkdir(parents=True, exist_ok=True)
            if not new_clip.exists():
                try:
                    os.link(old_clip, new_clip)
                except OSError:
                    shutil.copy2(old_clip, new_clip)
            payload["chunk_path"] = str(new_clip.resolve())
            batch.append(models.PointStruct(id=point.id, vector=point.vector, payload=payload))
            if len(batch) == 32:
                target.upsert(SOURCE_COLLECTION, points=batch, wait=True)
                batch.clear()
        if batch:
            target.upsert(SOURCE_COLLECTION, points=batch, wait=True)
        count = target.count(SOURCE_COLLECTION, exact=True).count
        if count != len(source_points):
            raise ValueError("The source snapshot has an unexpected number of chunks")
        data = {"chunks": count, "videos": len(sources), "source_collection": OLD_COLLECTION,
                "settings": settings()}
        MANIFEST.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
        return data
    finally:
        target.close()
        source.close()


def saved_descriptions():
    """Read complete checkpoint records and recover an interrupted last line."""
    if not DESCRIPTIONS.exists():
        return {}
    with DESCRIPTIONS.open("rb+") as file:
        contents = file.read()
        if contents and not contents.endswith(b"\n"):
            end = contents.rfind(b"\n") + 1
            file.truncate(end)
            contents = contents[:end]
    records = [json.loads(line) for line in contents.splitlines()]
    return {str(record["id"]): record for record in records}


def describe_batch(describer, points):
    """Describe a small batch with the same prompt and sampling as the app."""
    if len(points) == 1:
        return [describer.describe(video=points[0].payload["chunk_path"]).strip()]
    conversations = []
    metadata = []
    for point in points:
        frames, info = load_video(point.payload["chunk_path"], num_frames=describer.num_frames,
                                  backend="torchcodec")
        conversations.append([{"role": "user", "content": [
            {"type": "video", "video": frames},
            {"type": "text", "text": "In 2–4 sentences, describe the visible scenes, objects, people and actions. "
                                     "Include any clearly readable text exactly as shown. "
                                     "Include only details visible in the media; do not guess unclear text."},
        ]}])
        metadata.append(info)
    # Left padding keeps decoder-only generation aligned across different clips.
    describer.processor.tokenizer.padding_side = "left"
    inputs = describer.processor.apply_chat_template(
        conversations, tokenize=True, add_generation_prompt=True, return_dict=True,
        return_tensors="pt", enable_thinking=False, padding=True,
        video_metadata=metadata, do_sample_frames=False,
    ).to(describer.model.device)
    with torch.inference_mode():
        output = describer.model.generate(**inputs, max_new_tokens=256)
    texts = describer.processor.batch_decode(output[:, inputs["input_ids"].shape[1]:], skip_special_tokens=True)
    if len(texts) != len(points):
        raise ValueError("The visual model returned an unexpected number of descriptions")
    return [text.strip() for text in texts]


def create_descriptions(points):
    """Describe clips with Qwen3.5-4B FP8 and checkpoint every result."""
    completed = saved_descriptions()
    remaining = [p for p in points if str(p.id) not in completed]
    print(f"Descriptions: {len(completed)}/{len(points)} complete", flush=True)
    if not remaining:
        return completed
    describer = VisualDescriber()
    try:
        with DESCRIPTIONS.open("a", encoding="utf8") as file:
            for first in range(0, len(remaining), BATCH_SIZE):
                batch = remaining[first:first + BATCH_SIZE]
                start = time.perf_counter()
                texts = describe_batch(describer, batch)
                seconds = round(time.perf_counter() - start, 3)
                for point, text in zip(batch, texts):
                    if not text:
                        raise ValueError(f"No description for chunk {point.id}")
                    record = {"id": str(point.id), "description": text,
                              "batch_size": len(batch), "batch_seconds": seconds}
                    file.write(json.dumps(record, ensure_ascii=False) + "\n")
                    file.flush()
                    os.fsync(file.fileno())
                    completed[str(point.id)] = record
                print(f"Descriptions {len(completed)}/{len(points)}: {seconds} s for {len(batch)}", flush=True)
    finally:
        describer.flush()
    return completed


def build_index(points, descriptions, manifest):
    """Build the new index using updated descriptions and WeMM vectors."""
    if READY.exists():
        return
    client = QdrantClient(path=str(INDEX_DB))
    try:
        expected = {"embedding_model": "2b", "model_id": MODEL_ID}
        if not client.collection_exists(COLLECTION):
            client.create_collection(COLLECTION, vectors_config={
                name: models.VectorParams(size=2048, distance=models.Distance.COSINE)
                for name in VECTOR_NAMES}, metadata=expected)
        elif client.get_collection(COLLECTION).config.metadata != expected:
            raise ValueError("The evaluation index uses a different embedding model")
        done = {str(p.id) for p in read_points(client, COLLECTION)}
        todo = [p for p in points if str(p.id) not in done]
        print(f"Index: {len(done)}/{len(points)} chunks complete", flush=True)
        if todo:
            embedder = WeMMEmbedder()
            try:
                batch = []
                for position, point in enumerate(todo, len(done) + 1):
                    description = descriptions[str(point.id)]["description"]
                    vector = embedder.encode(text=description).detach().float().cpu().reshape(-1).tolist()
                    if len(vector) != 2048:
                        raise ValueError("Unexpected WeMM embedding size")
                    vectors = dict(point.vector)
                    vectors["description_vector"] = vector
                    payload = {**point.payload, "description": description}
                    batch.append(models.PointStruct(id=point.id, vector=vectors, payload=payload))
                    if len(batch) == 8:
                        client.upsert(COLLECTION, points=batch, wait=True)
                        batch.clear()
                    if position % 25 == 0:
                        print(f"Indexed {position}/{len(points)} chunks", flush=True)
                if batch:
                    client.upsert(COLLECTION, points=batch, wait=True)
            finally:
                embedder.flush()
        count = client.count(COLLECTION, exact=True).count
        if count != len(points):
            raise ValueError("The prepared index is incomplete")
        READY.write_text(json.dumps({**manifest, "collection": COLLECTION}, indent=2) + "\n", encoding="utf8")
    finally:
        client.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    manifest = snapshot_source()
    print(f"Copied {manifest['chunks']} chunks from {manifest['videos']} videos", flush=True)
    client = QdrantClient(path=str(SOURCE_DB))
    try:
        points = read_points(client, SOURCE_COLLECTION, vectors=True)
    finally:
        client.close()
    points.sort(key=lambda p: (p.payload["video_path"], p.payload["start"], str(p.id)))
    descriptions = create_descriptions(points)
    build_index(points, descriptions, manifest)
    print(f"Evaluation index ready: {INDEX_DB}", flush=True)
