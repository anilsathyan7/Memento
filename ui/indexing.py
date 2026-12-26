"""Prepare videos for search outside the user interface thread."""

from pathlib import Path

from PySide6.QtCore import QThread, Signal
from qdrant_client import QdrantClient, models

from config import EMBEDDING_MODELS, SCENE_MAX_DURATION
from video_utils import load_video


def prepare_video(video_path, db_path, chunks_dir, *, overlap=2, max_duration=SCENE_MAX_DURATION, embedding_cache=None, on_indexing=None,
                  check_only=False):
    """Reuse an existing complete index or prepare a video for search.

    Args:
        video_path: Path to the selected video.
        db_path: Local Qdrant data directory.
        chunks_dir: Directory for saved clips when indexing is needed.
        overlap: Overlap in seconds.
        max_duration: Maximum scene clip length in seconds.
        embedding_cache: Optional search model cache to release before indexing.
        on_indexing: Optional callback invoked when new indexing begins.
        check_only: Check for reusable data without starting indexing.

    Returns:
        A dictionary containing the video ID, path, and number of chunks.
    """
    video = load_video(video_path, include_video_id=True)
    source = str(video["path"])
    video_id = video["video_id"]
    collection, vector_size, model_id = EMBEDDING_MODELS["2b"]
    video_filter = models.Filter(must=[
        models.FieldCondition(key="video_id", match=models.MatchValue(value=video_id))
    ])

    # Check saved clips as well as the database before reporting the video ready.
    client = QdrantClient(path=str(db_path))
    try:
        if client.collection_exists(collection):
            config = client.get_collection(collection).config
            metadata = {"embedding_model": "2b", "model_id": model_id}
            if config.metadata != metadata and not (config.metadata is None):
                raise ValueError("The saved search data belongs to a different embedding model")
            vectors = config.params.vectors
            expected = {"video", "description_vector", "transcript_vector", "subtitles_vector"}
            if (not isinstance(vectors, dict) or not expected.issubset(vectors)
                    or any(vectors[name].size != vector_size or vectors[name].distance != models.Distance.COSINE
                           for name in expected)):
                raise ValueError("The saved search data has an incompatible vector configuration")
            count = 0
            complete = True
            path_changed = False
            offset = None
            while True:
                points, offset = client.scroll(
                    collection, scroll_filter=video_filter, limit=256, offset=offset,
                    with_payload=["video_path", "chunk_path"], with_vectors=False,
                )
                for point in points:
                    payload = point.payload or {}
                    clip_path = payload.get("chunk_path")
                    complete = complete and bool(clip_path) and Path(clip_path).is_file()
                    path_changed = path_changed or payload.get("video_path") != source
                count += len(points)
                if offset is None:
                    break
            if count and complete:
                if path_changed:
                    client.set_payload(collection, payload={"video_path": source},
                                       points=video_filter, wait=True)
                return {"video_id": video_id, "video_path": source, "chunks": count}
    finally:
        client.close()

    if check_only:
        return {"video_id": video_id, "video_path": source, "needs_indexing": True}

    # Import and load the models only when a new index is needed.
    from search_engine import WeMMSearch

    if on_indexing is not None:
        on_indexing()
    if embedding_cache is not None:
        embedding_cache.release()
    engine = WeMMSearch(db_path=str(db_path), chunks_dir=str(chunks_dir), overlap=overlap, max_duration=max_duration)
    try:
        return engine.index([source])[0]
    finally:
        engine.close()


class PreparationWorker(QThread):
    """Prepare a single video and report its result to the UI."""

    result_ready = Signal(str, bool, str)
    indexing_started = Signal(str)

    def __init__(self, video_path, db_path, chunks_dir, parent=None, *, chunking=None, embedding_cache=None,
                 check_only=False):
        super().__init__(parent)
        self.video_path = video_path
        self.db_path = db_path
        self.chunks_dir = chunks_dir
        self.chunking = dict(chunking or {})
        self.embedding_cache = embedding_cache
        self.check_only = check_only
        self.needs_indexing = False
        self.video_id = None

    def run(self):
        try:
            result = prepare_video(self.video_path, self.db_path, self.chunks_dir,
                                   embedding_cache=self.embedding_cache,
                                   on_indexing=lambda: self.indexing_started.emit(self.video_path),
                                   check_only=self.check_only, **self.chunking)
            if result:
                self.video_id = result["video_id"]
                self.needs_indexing = result.get("needs_indexing", False)
        except Exception as error:
            self.result_ready.emit(self.video_path, False, str(error) or type(error).__name__)
        else:
            self.result_ready.emit(self.video_path, True, "")
