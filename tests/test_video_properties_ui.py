"""Tests for video stream and indexing properties."""

import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@unittest.skipUnless(importlib.util.find_spec("PySide6") and importlib.util.find_spec("qdrant_client"),
                     "PySide6 and Qdrant are required")
class VideoPropertiesTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg and ffprobe are required")
    def test_detects_embedded_audio_and_subtitles_from_video(self):
        from PySide6.QtWidgets import QApplication
        from ui.video_properties import VideoPropertiesDialog

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            subtitle = root / "captions.srt"
            subtitle.write_text("1\n00:00:00,000 --> 00:00:00,400\nHello\n", encoding="utf-8")
            source, silent = root / "source.mkv", root / "silent.mkv"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=size=32x32:rate=5",
                            "-f", "lavfi", "-i", "sine=frequency=440", "-i", str(subtitle), "-t", "0.5",
                            "-c:v", "mpeg4", "-c:a", "aac", "-c:s", "srt", str(source)], check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(source), "-map", "0:v:0",
                            "-c", "copy", str(silent)], check=True)
            collection = {"name": "Test", "embedding_model": "omni"}
            dialog = VideoPropertiesDialog(source, collection, root / "db", status="ready", busy=True)
            self.assertIn("Yes (1 stream; aac)", dialog.audio_value.text())
            self.assertIn("Yes (1 stream; subrip)", dialog.subtitle_value.text())
            self.assertEqual(dialog.status_value.text(), "Ready")
            self.assertIn("unavailable", dialog.chunk_details.text())
            dialog.close()
            dialog = VideoPropertiesDialog(silent, collection, root / "db", status="failed", error="not indexed")
            self.assertEqual(dialog.audio_value.text(), "No")
            self.assertEqual(dialog.subtitle_value.text(), "No")
            self.assertEqual(dialog.status_value.text(), "Failed: not indexed")
            self.assertEqual(dialog.chunk_details.text(), "Not recorded")
            dialog.close()
            dialog = VideoPropertiesDialog(root / "missing.mp4", collection, root / "db")
            self.assertEqual(dialog.audio_value.text(), "Unavailable")
            self.assertEqual(dialog.subtitle_value.text(), "Unavailable")
            dialog.close()
        self.assertIsNotNone(app)

    def test_passes_video_id_and_model_to_index_lookup(self):
        from PySide6.QtWidgets import QApplication
        from ui.video_properties import VideoPropertiesDialog

        app = QApplication.instance() or QApplication([])
        metadata = {"streams": [], "duration": 10.0, "fps": 25.0}
        with patch("ui.video_properties.load_video", return_value=metadata), \
             patch("ui.video_properties.read_index_properties", return_value={
                 "chunks": 2, "settings": {"Uniform · 10 s chunks · 2 s overlap": 2}}) as lookup:
            dialog = VideoPropertiesDialog("/video.mp4", {"name": "Test", "embedding_model": "peav"},
                                           "/db", video_id="id")
            lookup.assert_called_once_with({"embedding_model": "peav", "videos": ["/video.mp4"]},
                                           "/db", video_id="id")
            self.assertEqual(dialog.chunk_details.text(), "Uniform · 10 s chunks · 2 s overlap")
            self.assertIn("#f1f6fb", dialog.audio_value.styleSheet())
            dialog.close()
        self.assertIsNotNone(app)
