"""Common interface for video indexing and search."""

import argparse
import json
import logging
import time
from pathlib import Path
from uuid import NAMESPACE_URL, uuid4, uuid5

from config import CHUNKS_DIR, DEFAULT_VIDEO, EMBEDDING_MODELS, SCENE_MAX_DURATION

from qdrant_client import QdrantClient, models
from tqdm import tqdm
from tqdm.contrib.logging import logging_redirect_tqdm

from multimodal_embedding import WeMMEmbedder
from speech_transcription import Transcriber
from subtitle_extraction import SubtitleExtractor
from video_chunking import chunk_video
from video_utils import load_video
from visual_description import VisualDescriber
from video_answering import QwenVideoAnswerer

logger = logging.getLogger(__name__)


class WeMMSearch:
    """Index and search video moments using WeMM and a local Qdrant database.

    Indexing stores clips, embeddings, visual descriptions, subtitles, and
    transcribed speech. Search accepts text, image, video, or spoken queries
    and can generate an answer from candidate clips.
    Call ``close()`` when finished to release the database.
    """

    def __init__(self, db_path: str = "qdrant_data", overlap: int = 2,
                 transcription_device: str = "cpu", recreate_collection: bool = False,
                 chunks_dir: str = CHUNKS_DIR, collection_name: str = None,
                 model_id: str = None, max_duration: int = SCENE_MAX_DURATION):
        """Initialize transcription and the local search index.

        Args:
            db_path: Local Qdrant data directory.
            overlap: Chunk overlap in seconds.
            transcription_device: Whisper device, such as "cpu" or "cuda".
            recreate_collection: Recreate the current collection when True.
            chunks_dir: Directory for saved video chunks.
            collection_name: Optional Qdrant collection name.
            model_id: Optional Hugging Face model identifier or local path.
            max_duration: Maximum scene clip length in seconds.
        """
        default_collection, self.vector_size, default_model_id = EMBEDDING_MODELS["2b"]
        if collection_name is not None and not collection_name.strip():
            raise ValueError("Collection name must not be empty")
        self.model_id = model_id or default_model_id
        self.collection = collection_name or default_collection
        self.model_metadata = {"embedding_model": "2b", "model_id": self.model_id}

        # Connect to the local Qdrant database.
        self.db_path = Path(db_path).expanduser().resolve()
        self.client = QdrantClient(path=str(self.db_path))

        # Store the chunking settings.
        self.overlap = overlap
        self.max_duration = max_duration
        self.chunks_dir = chunks_dir

        # Load transcription and initialize the GPU model references.
        self.embedder = None
        try:
            self.transcriber = Transcriber(device=transcription_device)
            self.subtitle_extractor = SubtitleExtractor()
        except Exception:
            self.client.close()
            raise
        self.visual_describer = None
 

        # Recreate the collection only when requested.
        collection_exists = self.client.collection_exists(self.collection)
        legacy = self.collection == "wemm_chunks_v2" and self.model_metadata == {
            "embedding_model": "2b", "model_id": "tencent/WeMM-Embedding-2B"}
        if collection_exists and recreate_collection:
            metadata = self.client.get_collection(self.collection).config.metadata
            if metadata != self.model_metadata and not (metadata is None and legacy):
                self.client.close()
                raise ValueError(f"Collection {self.collection} has different or missing embedding model metadata")
            self.client.delete_collection(self.collection)
            logger.info("Deleted collection %s for recreation", self.collection)
            collection_exists = False

        # Create a collection with separate video and text vectors.
        if not collection_exists:
            vector_names = ["video", "description_vector", "transcript_vector", "subtitles_vector"]
            self.client.create_collection(
                self.collection,
                vectors_config={name: models.VectorParams(size=self.vector_size, distance=models.Distance.COSINE)
                                for name in vector_names},
                metadata=self.model_metadata,
            )
            logger.info("Created collection %s with video and text vectors", self.collection)

        # Read the existing collection's vector configuration.
        else:
            config = self.client.get_collection(self.collection).config
            vectors = config.params.vectors
            expected = {"video", "description_vector", "transcript_vector", "subtitles_vector"}
            if config.metadata != self.model_metadata and not (config.metadata is None and legacy):
                self.client.close()
                raise ValueError(f"Collection {self.collection} has different or missing embedding model metadata")
            if not isinstance(vectors, dict) or not expected.issubset(vectors):
                self.client.close()
                raise ValueError(f"Collection {self.collection} has an incompatible vector configuration")
            if any(vectors[name].size != self.vector_size or vectors[name].distance != models.Distance.COSINE for name in expected):
                self.client.close()
                raise ValueError(f"Collection {self.collection} must use {self.vector_size}-dimensional cosine vectors")
            logger.info("Reusing collection %s with vector configuration: %s", self.collection, vectors)

        # Enable BM25 search on transcripts, subtitles, and descriptions.
        self.client.create_payload_index(
            self.collection, "transcript",
            models.TextIndexParams(type="text", tokenizer="word", lowercase=True, scoring=True),
        )
        self.client.create_payload_index(
            self.collection, "description",
            models.TextIndexParams(type="text", tokenizer="word", lowercase=True, scoring=True),
        )
        self.client.create_payload_index(
            self.collection, "subtitles",
            models.TextIndexParams(type="text", tokenizer="word", lowercase=True, scoring=True),
        )

    def _vector(self, embedding) -> list[float]:
        """Convert one model embedding to a Qdrant vector."""
        vector = embedding.detach().float().cpu().reshape(-1).tolist()
        size = getattr(self, "vector_size", 2048)
        if len(vector) != size:
            raise ValueError(f"Embedding model must produce one {size}-dimensional embedding")
        return vector

    def _load_embedder(self):
        """Load the WeMM embedding model."""
        default_id = EMBEDDING_MODELS["2b"][2]
        return WeMMEmbedder() if self.model_id == default_id else WeMMEmbedder(model_id=self.model_id)

    def _query_text(self, query: str = None, audio: str = None) -> str:
        """Combine a text query with transcribed speech, if provided."""
        query_text = query.strip() if query is not None else ""
        if audio is not None:
            spoken_text = self.transcriber.transcribe(str(audio), timestamps=False).strip()
            if not spoken_text:
                raise ValueError("Audio query contains no recognized speech")
            query_text = " ".join(part for part in (query_text, spoken_text) if part)
        return query_text

    def index(self, video_paths: list[str]) -> list[dict]:
        """Split, describe, and index each video with subtitles and transcribed speech.

        Args:
            video_paths: Paths to local video files.

        Returns:
            A list containing each video's ID, path, and indexed chunk count.
        """
        indexed = []
        index_start = time.perf_counter()
        for video_path in video_paths:
            video_start = time.perf_counter()

            # 1. Prepare the video's path, content ID, and metadata.
            video = load_video(video_path, include_video_id=True)
            source = video["path"]
            video_id = video["video_id"]
            logger.info("Indexing %s with video ID %s", source, video_id)

            # 2. Extract subtitles if the video has a subtitle stream.
            subtitles = []
            has_subtitles = any(stream.get("codec_type") == "subtitle" for stream in video["streams"])
            if has_subtitles:
                try:
                    subtitles = self.subtitle_extractor.extract(str(source))
                except ValueError as error:
                    logger.warning("Could not extract subtitles from %s: %s", source, error)
                else:
                    logger.info("Extracted %d subtitle segments from %s", len(subtitles), source)
            else:
                logger.info("No subtitle stream in %s; skipping subtitle extraction", source)

            # 3. Transcribe the audio if the video has an audio stream.
            transcript = []
            has_audio = any(stream.get("codec_type") == "audio" for stream in video["streams"])
            if has_audio:
                logger.info("Transcribing %s", source)
                transcript = self.transcriber.transcribe(str(source))
                logger.info("Transcribed %s with %d segments", source, len(transcript))
            else:
                logger.info("No audio stream in %s; skipping transcription", source)

            # 4. Split the video and save the clips.
            logger.info("Preparing video chunks for %s", source)
            folder = Path(self.chunks_dir).expanduser().resolve() / video_id / uuid4().hex
            logger.info("Saving video chunks in %s", folder)
            chunks = chunk_video(source, self.overlap, output_dir=folder, show_progress=True,
                                 max_duration=self.max_duration)
            if not chunks:
                raise ValueError(f"Video produced no chunks: {source}")

            # 5. Describe the chunks, then release the visual model.
            logger.info("Loading visual description model")
            self.visual_describer = VisualDescriber()
            try:
                with logging_redirect_tqdm():
                    descriptions = self.visual_describer.describe_chunks(chunks, show_progress=True)
            finally:
                self.visual_describer.flush()
                self.visual_describer = None

            # 6. Load WeMM and build one Qdrant point for each video chunk.
            logger.info("Loading embedding model")
            self.embedder = self._load_embedder()
            points = []
            try:
                for chunk_index, chunk in enumerate(tqdm(chunks, desc="Embedding chunks", unit="chunk")):

                    # Select subtitle and transcript segments that overlap the chunk.
                    segments = [segment for segment in transcript
                                if segment["start"] < chunk["end"] and segment["end"] > chunk["start"]]
                    subtitle_segments = [segment for segment in subtitles
                                         if segment["start"] < chunk["end"] and segment["end"] > chunk["start"]]

                    # Embed the chunk and each non-empty text field.
                    description = descriptions[chunk_index]["text"]
                    text_fields = {
                        "description": description,
                        "transcript": " ".join(segment["text"] for segment in segments),
                        "subtitles": " ".join(segment["text"] for segment in subtitle_segments),
                    }
                    vectors = {"video": self._vector(self.embedder.encode(video=chunk["path"]))}
                    for field, text in text_fields.items():
                        if text.strip():
                            vectors[f"{field}_vector"] = self._vector(self.embedder.encode(text=text))

                    # Attach the source metadata and timestamped text segments.
                    point_id = str(uuid5(NAMESPACE_URL, f"{video_id}:{chunk['start']}:{chunk['end']}"))
                    points.append(models.PointStruct(
                        id=point_id, vector=vectors,
                        payload={"video_id": video_id, "video_path": str(source), "chunk_path": chunk["path"],
                                 "chunk_index": chunk_index, "start": chunk["start"], "end": chunk["end"],
                                 "chunk_duration": self.max_duration,
                                 "overlap": self.overlap,
                                 "split_mode": "auto",
                                 **text_fields, "transcript_source": "audio" if has_audio else None,
                                 "transcript_segments": segments,
                                 "subtitle_segments": subtitle_segments},
                    ))
            finally:
                self.embedder.flush()
                self.embedder = None

            # 7. Upsert only after the whole video is prepared.
            if points:
                self.client.upsert(self.collection, points=points, wait=True)
            current_ids = {point.id for point in points}
            video_filter = models.Filter(must=[models.FieldCondition(key="video_id", match=models.MatchValue(value=video_id))])

            # 8. Remove old points for this video that aren't in the new set.
            stale_ids = []
            offset = None
            while True:
                existing, offset = self.client.scroll(
                    self.collection, scroll_filter=video_filter, limit=256, offset=offset,
                    with_payload=False, with_vectors=False,
                )
                stale_ids.extend(point.id for point in existing if point.id not in current_ids)
                if offset is None:
                    break
            if stale_ids:
                self.client.delete(self.collection, points_selector=models.PointIdsList(points=stale_ids), wait=True)
            indexed.append({"video_id": video_id, "video_path": str(source), "chunks": len(points)})
            logger.info("Indexed %d chunks from %s in %.2f seconds",
                        len(points), source, time.perf_counter() - video_start)
            
        logger.info("Indexed %d videos in %.2f seconds", len(indexed), time.perf_counter() - index_start)
        return indexed

    def search(self, query: str = None, limit: int = 4, video_id: str = None, *,
               image: str = None, video: str = None, audio: str = None,
               video_ids: list[str] = None) -> list[dict]:
        """Find relevant clips with hybrid text and vector search.

        Args:
            query: Optional text query.
            limit: Maximum number of results.
            video_id: Restrict the search to one source video.
            image: Optional image query.
            video: Optional video query.
            audio: Optional spoken query, transcribed before search.
            video_ids: Restrict the search to these source videos.

        Returns:
            Matching chunks with scores and source timestamps.
        """
        search_start = time.perf_counter()
        query_text = query.strip() if query is not None else ""
        if limit <= 0:
            raise ValueError("Result limit must be positive")
        if video_ids is not None:
            if video_id is not None:
                raise ValueError("Provide video_id or video_ids, not both")
            if (not isinstance(video_ids, (list, tuple)) or not video_ids
                    or any(not isinstance(item, str) or not item.strip() for item in video_ids)):
                raise ValueError("video_ids must contain at least one non-empty video ID")
        if not query_text and image is None and video is None and audio is None:
            raise ValueError("Provide a text, image, video, or audio query")

        # 1. Transcribe speech and describe query media for the text branches.
        query_text = self._query_text(query_text, audio)
        descriptions = []
        if image is not None or video is not None:
            cache = getattr(self, "embedding_cache", None)
            if cache is not None:
                cache.release()
            self.visual_describer = VisualDescriber()
            try:
                if image is not None:
                    descriptions.append(self.visual_describer.describe(image=str(image)))
                if video is not None:
                    descriptions.append(self.visual_describer.describe(video=str(video)))
            finally:
                self.visual_describer.flush()
                self.visual_describer = None
        search_text = " ".join(part.strip() for part in [query_text, *descriptions] if part.strip())
        if not search_text:
            raise ValueError("Hybrid search requires text or a visual description")

        video_filter = None
        if video_id is not None:
            video_filter = models.Filter(must=[models.FieldCondition(key="video_id", match=models.MatchValue(value=video_id))])
        elif video_ids is not None:
            video_filter = models.Filter(must=[models.FieldCondition(key="video_id", match=models.MatchAny(any=list(dict.fromkeys(video_ids))))])

        # 2. Embed the multimodal query and its textual description.
        inputs = {}
        if query_text:
            inputs["text"] = query_text
        if image is not None:
            inputs["image"] = str(image)
        if video is not None:
            inputs["video"] = str(video)
        cache = getattr(self, "embedding_cache", None)
        self.embedder = cache.get() if cache is not None else self._load_embedder()
        try:
            vector = self._vector(self.embedder.encode(**inputs))
            text_vector = (self._vector(self.embedder.encode(text=search_text))
                           if image is not None or video is not None else vector)
        except Exception:
            if cache is not None:
                cache.release()
            raise
        finally:
            if cache is None:
                self.embedder.flush()
            self.embedder = None

        # 3. Fuse video and text vectors with text search rankings.
        prefetch_limit = max(limit * 5, 20)
        prefetch = [
            models.Prefetch(query=vector, using="video", filter=video_filter, limit=prefetch_limit),
            models.Prefetch(query=text_vector, using="description_vector", filter=video_filter, limit=prefetch_limit),
            models.Prefetch(query=text_vector, using="transcript_vector", filter=video_filter, limit=prefetch_limit),
            models.Prefetch(query=text_vector, using="subtitles_vector", filter=video_filter, limit=prefetch_limit),
            models.Prefetch(query=models.TextQuery(text=search_text), using="transcript", filter=video_filter, limit=prefetch_limit),
            models.Prefetch(query=models.TextQuery(text=search_text), using="subtitles", filter=video_filter, limit=prefetch_limit),
            models.Prefetch(query=models.TextQuery(text=search_text), using="description", filter=video_filter, limit=prefetch_limit),
        ]
        result = self.client.query_points(self.collection, prefetch=prefetch,
                                          query=models.FusionQuery(fusion=models.Fusion.RRF),
                                          query_filter=video_filter, limit=limit)
        results = [{"score": point.score, **point.payload} for point in result.points]
        logger.info("Search returned %d results in %.2f seconds", len(results), time.perf_counter() - search_start)
        return results

    def answer(self, query: str = None, limit: int = 4, video_id: str = None, *,
               image: str = None, video: str = None, audio: str = None,
               video_ids: list[str] = None, max_video_resolution: int = None, thinking: bool = False,
               video_fps: float = 2.0, reranking: bool = False, rerank_limit: int = 10) -> dict:
        """Search for clips and answer from their visual and text evidence.

        Args:
            query: Optional text question.
            limit: Maximum number of candidate clips.
            video_id: Restrict the search to one video.
            image: Optional query image.
            video: Optional query video.
            audio: Optional spoken query.
            video_ids: Restrict the search to these video IDs.
            max_video_resolution: Optional maximum video side length in pixels.
            thinking: Whether to enable the answer model's thinking mode.
            video_fps: Frame sampling rate for video input to the answer model.
            reranking: Whether to rerank the search results before answering.
            rerank_limit: Number of search candidates to consider for reranking.

        Returns:
            An answer and numbered sources with timestamps.
        """
        if audio is not None:
            query = self._query_text(query, audio)
        results = self.search(query, limit=max(limit, rerank_limit) if reranking else limit,
                              video_id=video_id, image=image, video=video,
                              video_ids=video_ids)
        if not results:
            return {"status": "insufficient_evidence", "answer": "No relevant video clips were found.",
                    "evidence": [], "sources": []}
        cache = getattr(self, "embedding_cache", None)
        if cache is not None:
            cache.release()
        if reranking:
            from video_reranking import rerank_candidates

            results = rerank_candidates(query, results, image=image, video=video)[:limit]
        answerer = QwenVideoAnswerer(max_video_resolution=max_video_resolution, thinking=thinking, video_fps=video_fps)
        try:
            return answerer.answer(results, query, image=image, video=video)
        finally:
            answerer.flush()

    def close(self):
        """Close the local Qdrant database."""
        self.client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", default=DEFAULT_VIDEO, help="Video to index or search")
    parser.add_argument("--query-text", "--query", help="Text to search for")
    parser.add_argument("--query-image", help="Image query path or URL")
    parser.add_argument("--query-video", help="Video query path or URL")
    parser.add_argument("--query-audio", help="Audio file containing a spoken query")
    parser.add_argument("--skip-index", action="store_true", help="Search existing data without re-indexing")
    parser.add_argument("--collection-name", help="Qdrant collection name")
    parser.add_argument("--answer", action="store_true", help="Generate an answer from the retrieved clips")
    parser.add_argument("--limit", type=int, default=4, help="Maximum candidates (default: 4)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    if args.limit <= 0:
        parser.error("candidate limit must be positive")
    if not any((args.query_text, args.query_image, args.query_video, args.query_audio)):
        args.query_text = "an animal on the ground"
    engine = WeMMSearch(collection_name=args.collection_name)
    try:
        if args.skip_index:
            video_id = load_video(args.video, include_video_id=True)["video_id"]
            video_filter = models.Filter(must=[models.FieldCondition(key="video_id", match=models.MatchValue(value=video_id))])
            if engine.client.count(engine.collection, count_filter=video_filter, exact=True).count == 0:
                parser.error("no indexed chunks found for this video; run without --skip-index first")
        else:
            video_id = engine.index([args.video])[0]["video_id"]
        operation = engine.answer if args.answer else engine.search
        result = operation(args.query_text, limit=args.limit, video_id=video_id,
                           image=args.query_image, video=args.query_video, audio=args.query_audio)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    finally:
        engine.close()
