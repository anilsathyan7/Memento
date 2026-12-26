"""Show source streams and recorded indexing details for one video."""

import logging
from pathlib import Path

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QVBoxLayout

from config import EMBEDDING_MODEL_LABELS
from ui.collection_properties import read_index_properties
from ui.property_widgets import add_property_row, format_chunk_settings
from video_utils import load_video

logger = logging.getLogger(__name__)


def _stream_description(streams, stream_type):
    """Describe streams present in the container, without inferring content."""
    matching = [stream for stream in streams if stream.get("codec_type") == stream_type]
    if not matching:
        return "No"
    codecs = sorted({stream.get("codec_name") for stream in matching if stream.get("codec_name")})
    suffix = f"; {', '.join(codecs)}" if codecs else ""
    return f"Yes ({len(matching)} {'stream' if len(matching) == 1 else 'streams'}{suffix})"


class VideoPropertiesDialog(QDialog):
    """Display a video's source streams and its collection's indexed chunks."""

    def __init__(self, video_path, collection, db_path, *, status=None, error="", video_id=None,
                 busy=False, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Video Properties")
        self.resize(500, 300)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)

        def row(label, value):
            return add_property_row(form, self, label, value)

        row("Video", Path(video_path).name)
        row("Source File", str(video_path))
        row("Collection", collection["name"])
        row("Embedding Model", EMBEDDING_MODEL_LABELS[collection["embedding_model"]])
        status_label = {"ready": "Ready", "preparing": "Preparing", "failed": "Failed",
                        "removing": "Removing"}.get(status, "Not checked")
        self.status_value = row("Preparation Status", f"{status_label}: {error}" if error else status_label)

        try:
            metadata = load_video(video_path)
        except Exception as exception:
            logger.warning("Could not read video properties for %s: %s", video_path, exception)
            self.audio_value = row("Audio Streams", "Unavailable")
            self.subtitle_value = row("Embedded Subtitles", "Unavailable")
            row("Source Details", f"Could not read video metadata: {exception}")
        else:
            self.audio_value = row("Audio Streams", _stream_description(metadata["streams"], "audio"))
            self.subtitle_value = row("Embedded Subtitles", _stream_description(metadata["streams"], "subtitle"))
            row("Duration", f'{metadata["duration"]:g} s')
            if metadata["fps"] is not None:
                row("Frame Rate", f'{metadata["fps"]:g} fps')

        if busy:
            message = "Chunk details are unavailable while a search or preparation is running."
        else:
            try:
                index = read_index_properties({"embedding_model": collection["embedding_model"],
                                               "videos": [str(video_path)]}, db_path, video_id=video_id)
            except Exception as exception:
                logger.warning("Could not read indexed video properties: %s", exception)
                message = f"Could not read the saved index: {exception}"
            else:
                row("Indexed Chunks", index["chunks"])
                message = format_chunk_settings(index["settings"])
        self.chunk_details = row("Chunk Settings", message)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
