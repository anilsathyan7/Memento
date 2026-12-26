"""Keep the search embedding model ready between compatible operations."""

from threading import RLock

from PySide6.QtCore import QThread


class EmbeddingCache:
    """Own one lazily loaded embedding model."""

    def __init__(self):
        self._model = None
        self._lock = RLock()

    def get(self):
        """Load the model if needed and return it."""
        with self._lock:
            if self._model is None:
                from multimodal_embedding import WeMMEmbedder

                self._model = WeMMEmbedder()
            return self._model

    def release(self):
        """Release the model before another GPU-heavy task."""
        with self._lock:
            if self._model is not None:
                self._model.flush()
                self._model = None


class EmbeddingLoadWorker(QThread):
    """Load the embedding model without blocking the desktop."""

    def __init__(self, cache, parent=None):
        super().__init__(parent)
        self.cache = cache
        self.error = None

    def run(self):
        try:
            self.cache.get()
        except Exception as error:
            self.error = str(error)
