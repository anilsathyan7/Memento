import importlib.util
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

HAS_DEPS = all(importlib.util.find_spec(name) for name in (
    "PySide6", "qdrant_client", "torch", "faster_whisper", "transformers", "qwen_vl_utils",
))


@unittest.skipUnless(HAS_DEPS, "PySide6, Qdrant and model dependencies are required")
class PreparationTests(unittest.TestCase):

    def test_constructor_failure_releases_database_for_retry(self):
        from qdrant_client import QdrantClient
        from search_engine import WeMMSearch

        with tempfile.TemporaryDirectory() as temp:
            db = str(Path(temp) / "db")
            with patch("search_engine.Transcriber", side_effect=RuntimeError("model unavailable")):
                with self.assertRaisesRegex(RuntimeError, "model unavailable"):
                    WeMMSearch(db_path=db)
            client = QdrantClient(path=db)
            client.close()

    def test_reuses_index_and_updates_moved_source_path(self):
        from qdrant_client import QdrantClient, models
        from ui.indexing import prepare_video

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            video = root / "moved.mp4"
            clip = root / "clip.mp4"
            video.touch()
            clip.touch()
            db = root / "db"
            client = QdrantClient(path=str(db))
            client.create_collection("wemm_chunks_v2", vectors_config={
                name: models.VectorParams(size=2048, distance=models.Distance.COSINE)
                for name in ("video", "description_vector", "transcript_vector", "subtitles_vector")
            })
            client.upsert("wemm_chunks_v2", points=[models.PointStruct(
                id=1, vector={"video": [1.0] + [0.0] * 2047},
                payload={"video_id": "same-id", "video_path": str(root / "old.mp4"), "chunk_path": str(clip)},
            )])
            client.close()

            with patch("ui.indexing.load_video", return_value={"path": video, "video_id": "same-id"}), \
                 patch("search_engine.WeMMSearch") as engine:
                cache = MagicMock()
                on_indexing = MagicMock()
                result = prepare_video(video, db, root / "chunks", overlap=3, embedding_cache=cache,
                                       on_indexing=on_indexing, check_only=True)
                engine.assert_not_called()
                cache.release.assert_not_called()
                on_indexing.assert_not_called()
            self.assertEqual(result, {"video_id": "same-id", "video_path": str(video), "chunks": 1})
            client = QdrantClient(path=str(db))
            try:
                points, _ = client.scroll("wemm_chunks_v2", with_payload=True)
                self.assertEqual(points[0].payload["video_path"], str(video))
            finally:
                client.close()

    def test_missing_saved_clip_rebuilds_index_and_closes_engine(self):
        from qdrant_client import QdrantClient, models
        from ui.indexing import prepare_video

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            video = root / "video.mp4"
            video.touch()
            db = root / "db"
            client = QdrantClient(path=str(db))
            client.create_collection("wemm_chunks_v2", vectors_config={
                name: models.VectorParams(size=2048, distance=models.Distance.COSINE)
                for name in ("video", "description_vector", "transcript_vector", "subtitles_vector")
            })
            client.upsert("wemm_chunks_v2", points=[models.PointStruct(
                id=1, vector={"video": [1.0] + [0.0] * 2047},
                payload={"video_id": "id", "video_path": str(video), "chunk_path": str(root / "missing.mp4")},
            )])
            client.close()

            with patch("ui.indexing.load_video", return_value={"path": video, "video_id": "id"}), \
                 patch("search_engine.WeMMSearch") as engine:
                cache = MagicMock()
                on_indexing = MagicMock()
                pending = prepare_video(video, db, root / "chunks", embedding_cache=cache,
                                        on_indexing=on_indexing, check_only=True)
                self.assertTrue(pending["needs_indexing"])
                engine.assert_not_called()
                cache.release.assert_not_called()
                on_indexing.assert_not_called()
                engine.return_value.index.return_value = [{"video_id": "id", "chunks": 1}]
                self.assertEqual(prepare_video(video, db, root / "chunks", max_duration=12, embedding_cache=cache,
                                               on_indexing=on_indexing)["video_id"], "id")
                engine.assert_called_once_with(db_path=str(db), chunks_dir=str(root / "chunks"), overlap=2,
                                               max_duration=12)
                cache.release.assert_called_once()
                on_indexing.assert_called_once()
                engine.return_value.index.assert_called_once_with([str(video)])
                engine.return_value.close.assert_called_once()

    def test_ready_videos_are_checked_while_model_loads_and_new_indexing_waits(self):
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QTreeWidgetItem
        from ui.main import COLLECTION_ROLE, STATUS_ROLE, MainWindow

        app = QApplication.instance() or QApplication([])
        gate = threading.Event()
        calls = []

        def fake_prepare(path, _db, _chunks, *, check_only, on_indexing, **_kwargs):
            calls.append((Path(path).name, check_only))
            result = {"video_id": Path(path).stem, "video_path": path}
            if Path(path).name == "new.mp4":
                if check_only:
                    result["needs_indexing"] = True
                else:
                    on_indexing()
            return result

        with tempfile.TemporaryDirectory() as temp, \
             patch("ui.main.EmbeddingCache") as cache_class, \
             patch("ui.main.QAudioOutput"), patch("ui.main.QMediaPlayer"), \
             patch.object(MainWindow, "populate_collections"), \
             patch.object(MainWindow, "update_recent_collections"), \
             patch("ui.indexing.prepare_video", side_effect=fake_prepare):
            cache_class.return_value.get.side_effect = lambda: gate.wait(5)
            window = MainWindow()
            try:
                window.collection_path = Path(temp) / "collection.json"
                root = QTreeWidgetItem(window.ui.videoList, ["Collection"])
                root.setData(0, COLLECTION_ROLE, str(window.collection_path))
                window._collection_items[window.collection_path] = root
                ready = str(Path(temp) / "ready.mp4")
                new = str(Path(temp) / "new.mp4")
                window.add_video_rows([new, ready])
                self.assertEqual(window.ui.emptyStateLabel.text(), "Loading…")
                self.assertFalse(window.ui.emptyState.isHidden())
                self.assertTrue(window.ui.videoContainer.isHidden())
                for _ in range(200):
                    if (window._video_items[ready].data(0, STATUS_ROLE) == "ready"
                            and any(job[0] == "index" for job in window._preparation_queue)):
                        break
                    QTest.qWait(10)
                self.assertIsNotNone(window._preload_worker)
                self.assertEqual(window._video_items[ready].data(0, STATUS_ROLE), "ready")
                self.assertEqual(window._video_items[new].data(0, STATUS_ROLE), "waiting")
                self.assertNotIn(("new.mp4", False), calls)
                gate.set()
                for _ in range(200):
                    if window._video_items[new].data(0, STATUS_ROLE) == "ready":
                        break
                    QTest.qWait(10)
                self.assertEqual(window._video_items[new].data(0, STATUS_ROLE), "ready")
                self.assertIn(("new.mp4", False), calls)
            finally:
                gate.set()
                for _ in range(200):
                    if window._preload_worker is None and window._preparation_worker is None:
                        break
                    QTest.qWait(10)
                window.close()
        self.assertIsNotNone(app)




if __name__ == "__main__":
    unittest.main()
