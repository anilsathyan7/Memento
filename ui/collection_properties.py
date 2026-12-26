"""Display collection information and recorded chunking settings."""

import logging
from collections import Counter
from pathlib import Path

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QVBoxLayout
from qdrant_client import QdrantClient, models

from config import EMBEDDING_MODEL_LABELS, EMBEDDING_MODELS
from ui.property_widgets import add_property_row, format_chunk_settings

logger = logging.getLogger(__name__)


def _seconds(value):
    """Format recorded seconds without assuming missing metadata is a default."""
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
        return f"{value:g} s"
    return "not recorded"


def _chunk_setting(payload):
    """Describe one chunk's recorded split mode and settings."""
    mode = payload.get("split_mode")
    duration = _seconds(payload.get("chunk_duration"))
    overlap = _seconds(payload.get("overlap"))
    if mode == "uniform":
        return f"Uniform · {duration} chunks · {overlap} overlap"
    if mode == "auto":
        return f"Scene-based (TransNetV2) · {duration} maximum · {overlap} overlap for long scenes"
    if mode == "pyscene":
        return f"Scene-based (PySceneDetect) · {duration} maximum · {overlap} overlap for long scenes"
    return f"Mode not recorded · {duration} length · {overlap} overlap"


def read_index_properties(data, db_path, *, video_id=None):
    """Read recorded settings for matching source paths, without changing the index.

    Returns counts of matching videos and chunks, plus chunk configurations.
    Paths are matched against stored metadata, so moved files may not match yet.
    """
    video_paths = [str(Path(path).expanduser().resolve()) for path in data["videos"]]
    if not video_paths or not Path(db_path).exists():
        return {"videos": 0, "chunks": 0, "settings": {}}

    model = data["embedding_model"]
    collection, _size, model_id = EMBEDDING_MODELS[model]
    client = QdrantClient(path=str(db_path))
    try:
        if not client.collection_exists(collection):
            return {"videos": 0, "chunks": 0, "settings": {}}
        metadata = client.get_collection(collection).config.metadata
        expected = {"embedding_model": model, "model_id": model_id}
        if metadata != expected and not (model == "2b" and metadata is None):
            raise ValueError("The index belongs to a different embedding model")

        condition = (models.FieldCondition(key="video_id", match=models.MatchValue(value=video_id))
                     if video_id else models.FieldCondition(key="video_path", match=models.MatchAny(any=video_paths)))
        query_filter = models.Filter(must=[condition])
        matched_paths = set()
        settings = Counter()
        offset = None
        while True:
            points, offset = client.scroll(
                collection, scroll_filter=query_filter, limit=256, offset=offset,
                with_payload=["video_path", "split_mode", "chunk_duration", "overlap"], with_vectors=False,
            )
            for point in points:
                payload = point.payload or {}
                matched_paths.add(payload.get("video_path"))
                settings[_chunk_setting(payload)] += 1
            if offset is None:
                break
        return {"videos": len(matched_paths), "chunks": sum(settings.values()), "settings": dict(settings)}
    finally:
        client.close()


class CollectionPropertiesDialog(QDialog):
    """Show a collection's model and the settings saved with its indexed chunks."""

    def __init__(self, collection_path, data, db_path, search_mode, *, busy=False, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Collection Properties")
        self.resize(500, 280)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)

        def row(label, value, *, tooltip=None):
            return add_property_row(form, self, label, value, tooltip=tooltip)

        model = data["embedding_model"]
        row("Collection", data["name"])
        row("Embedding Model", EMBEDDING_MODEL_LABELS[model])
        row("Search Index", EMBEDDING_MODELS[model][0] if model in EMBEDDING_MODELS else "No longer supported")
        row("Videos", len(data["videos"]))
        row("Search Mode", search_mode.capitalize(), tooltip="Current app setting; not stored per collection.")
        row("Collection ID", Path(collection_path).stem, tooltip=str(Path(collection_path).expanduser().resolve()))

        if model not in EMBEDDING_MODELS:
            message = "This collection uses an unsupported embedding model. Create a new collection to re-index its videos."
        elif busy:
            message = "Chunk details are unavailable while a search or preparation is running."
        else:
            try:
                index = read_index_properties(data, db_path)
            except Exception as error:
                logger.warning("Could not read collection index properties: %s", error)
                message = f"Could not read the saved index: {error}"
            else:
                row("Indexed Videos", f'{index["videos"]}/{len(data["videos"])}',
                    tooltip="Matched by saved source path; moved videos may need preparation again.")
                row("Indexed Chunks", index["chunks"])
                settings = index["settings"]
                message = format_chunk_settings(settings)
                if index["videos"] < len(data["videos"]):
                    if not message.startswith("• "):
                        message = f"• {message}"
                    message += "\n• Some videos are not indexed or their paths have changed."
        self.chunk_details = row("Chunk Settings", message)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
