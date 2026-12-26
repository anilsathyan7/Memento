"""Checks for the fixed app pipeline and existing collections."""

import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from search_engine import WeMMSearch


class FixedPipelineTests(unittest.TestCase):
    def test_chunk_video_uses_detected_scene_intervals(self):
        from video_chunking import chunk_video

        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "source.mp4"
            source.touch()
            with patch("video_chunking.load_video", return_value={"path": source, "duration": 8}), \
                 patch("video_chunking.scene_intervals", return_value=[(0, 3), (3, 8)]) as detect, \
                 patch("video_chunking.subprocess.run") as ffmpeg:
                ffmpeg.return_value.stdout = b"video"
                chunks = chunk_video(source, overlap=1, max_duration=12)
            detect.assert_called_once_with(source, 8, 1, max_duration=12, show_progress=False)
            self.assertEqual([(c["start"], c["end"]) for c in chunks], [(0, 3), (3, 8)])
            self.assertEqual(ffmpeg.call_count, 2)
            self.assertTrue(all(c["data"] == b"video" for c in chunks))

    def test_answer_transcribes_once_and_releases_qwen_on_failure(self):
        engine = WeMMSearch.__new__(WeMMSearch)
        engine.transcriber = MagicMock()
        engine.transcriber.transcribe.return_value = "a red bus"
        clips = [{"chunk_path": "clip.mp4", "start": 3, "end": 8}]
        with patch.object(engine, "search", return_value=clips) as search, \
             patch("search_engine.QwenVideoAnswerer") as qwen:
            qwen.return_value.answer.side_effect = RuntimeError("generation failed")
            with self.assertRaisesRegex(RuntimeError, "generation failed"):
                engine.answer("Find", audio="question.wav", video_ids=["one"], max_video_resolution=800)
            engine.transcriber.transcribe.assert_called_once_with("question.wav", timestamps=False)
            search.assert_called_once_with("Find a red bus", limit=4, video_id=None, image=None,
                                           video=None, video_ids=["one"])
            qwen.assert_called_once_with(max_video_resolution=800, thinking=False, video_fps=2.0)
            qwen.return_value.flush.assert_called_once()

    def test_answer_releases_cached_embedder_before_loading_answer_model(self):
        engine = WeMMSearch.__new__(WeMMSearch)
        engine.embedding_cache = MagicMock()
        clip = {"chunk_path": "clip.mp4", "start": 0, "end": 1}
        with patch.object(engine, "search", return_value=[clip]), \
             patch("search_engine.QwenVideoAnswerer") as answerer:
            answerer.side_effect = lambda **kwargs: (engine.embedding_cache.release.assert_called_once() or MagicMock())
            engine.answer("scene")

    def test_legacy_collection_is_refused_without_changing_the_file(self):
        from ui.collections import load_collection
        from ui.main import MainWindow

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "old.json"
            original = json.dumps({"version": 1, "name": "Old", "videos": [], "embedding_model": "omni"})
            path.write_text(original)
            self.assertEqual(load_collection(path)["embedding_model"], "omni")
            window = SimpleNamespace(collection_path=None, can_switch_collection=lambda: True)
            with patch("ui.main.QMessageBox.warning") as warning:
                self.assertFalse(MainWindow.open_collection_file(window, path))
            self.assertIn("no longer supported", warning.call_args.args[2])
            self.assertEqual(path.read_text(), original)
