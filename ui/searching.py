"""Run collection searches without blocking the desktop interface."""

from PySide6.QtCore import QThread, Signal


def search_videos(query, video_ids, db_path, options=None, *, image=None, video=None, audio=None, embedding_cache=None):
    """Search only the supplied video IDs and release the local database."""
    from search_engine import WeMMSearch

    engine = WeMMSearch(db_path=str(db_path))
    engine.embedding_cache = embedding_cache
    try:
        if options and options.get("mode") == "fast":
            # Transcribe once, then retrieve a wider pool only when reranking.
            query = engine._query_text(query, audio)
            reranking = options.get("reranking", False)
            limit = options.get("limit", 4)
            results = engine.search(query, limit=10 if reranking else limit, video_ids=video_ids,
                                    image=image, video=video)
            if reranking and results:
                from video_reranking import rerank_candidates

                if embedding_cache is not None:
                    embedding_cache.release()
                results = rerank_candidates(query, results, image=image, video=video)
            return results[:limit]
        media = {key: value for key, value in (("image", image), ("video", video), ("audio", audio))
                 if value is not None}
        search_options = {}
        if options:
            search_options["limit"] = options["limit"]
            if options.get("max_video_resolution"):
                search_options["max_video_resolution"] = options["max_video_resolution"]
            if "video_fps" in options:
                search_options["video_fps"] = options["video_fps"]
            search_options["thinking"] = options.get("thinking", False)
        return engine.answer(query, video_ids=video_ids, **search_options, **media)
    finally:
        engine.close()


class SearchWorker(QThread):
    """Return search results or an error from a background thread."""

    result_ready = Signal(object, str)

    def __init__(self, query, video_ids, db_path, parent=None, *, options=None, attachments=None, embedding_cache=None):
        super().__init__(parent)
        self.query = query
        self.video_ids = video_ids
        self.db_path = db_path
        self.options = options
        self.attachments = dict(attachments or {})
        self.embedding_cache = embedding_cache

    def run(self):
        try:
            results = search_videos(self.query, self.video_ids, self.db_path, self.options,
                                    embedding_cache=self.embedding_cache, **self.attachments)
        except Exception as error:
            self.result_ready.emit([], str(error) or type(error).__name__)
        else:
            self.result_ready.emit(results, "")
