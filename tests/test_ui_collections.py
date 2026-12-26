import importlib.util
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import MagicMock, patch, sentinel

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HAS_DEPS = all(importlib.util.find_spec(name) for name in ("PySide6", "qdrant_client"))


@unittest.skipUnless(HAS_DEPS, "PySide6 and Qdrant are required")
class CollectionTests(unittest.TestCase):
    def test_chunk_properties_identify_each_scene_detector(self):
        from ui.collection_properties import _chunk_setting

        for mode, detector in (("auto", "TransNetV2"), ("pyscene", "PySceneDetect")):
            with self.subTest(mode=mode):
                value = _chunk_setting({"split_mode": mode, "chunk_duration": 30, "overlap": 2})
                self.assertIn(detector, value)
                self.assertIn("30 s maximum", value)


    def test_properties_dialog_does_not_open_index_when_busy(self):
        from PySide6.QtWidgets import QApplication, QLabel
        from ui.collection_properties import CollectionPropertiesDialog

        app = QApplication.instance() or QApplication([])
        with patch("ui.collection_properties.read_index_properties") as read_index:
            dialog = CollectionPropertiesDialog("collection.json", {"name": "Travel", "embedding_model": "2b", "videos": []},
                                                "db", "hybrid", busy=True)
            self.assertIn("unavailable", dialog.chunk_details.text())
            texts = [label.text() for label in dialog.findChildren(QLabel)]
            self.assertIn("WeMM 2B", texts)
            self.assertIn("Hybrid", texts)
            read_index.assert_not_called()
            dialog.close()
        self.assertIsNotNone(app)

    def test_properties_values_are_styled_and_paths_and_counts_are_compact(self):
        from PySide6.QtWidgets import QApplication, QLabel
        from ui.collection_properties import CollectionPropertiesDialog

        app = QApplication.instance() or QApplication([])
        data = {"name": "Travel", "embedding_model": "2b", "videos": ["/a", "/b", "/c"]}
        index = {"videos": 3, "chunks": 6, "settings": {"Uniform · 10 s chunks · 2 s overlap": 6}}
        with patch("ui.collection_properties.read_index_properties", return_value=index):
            dialog = CollectionPropertiesDialog("/some/location/collections/travel.json", data, "db", "hybrid")
            labels = {label.text(): label for label in dialog.findChildren(QLabel)}
            self.assertIn("3/3", labels)
            self.assertIn("travel", labels)
            self.assertEqual(labels["travel"].toolTip(), "/some/location/collections/travel.json")
            self.assertIn("#f1f6fb", labels["3/3"].styleSheet())
            self.assertEqual(dialog.chunk_details.text(), "Uniform · 10 s chunks · 2 s overlap")
            dialog.close()
        index = {"videos": 2, "chunks": 6, "settings": {"Uniform · 10 s": 4, "Scene-based · 30 s": 2}}
        with patch("ui.collection_properties.read_index_properties", return_value=index):
            dialog = CollectionPropertiesDialog("/some/location/collections/travel.json", data, "db", "hybrid")
            self.assertTrue(all(line.startswith("• ") for line in dialog.chunk_details.text().splitlines()))
            dialog.close()
        self.assertIsNotNone(app)


    def test_collection_file_validation_and_no_overwrite(self):
        from ui.collections import load_collection, save_collection

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "Travel.json"
            videos = [str(Path(temp) / "video.mp4")]
            save_collection(path, "Travel", videos, create=True)
            with self.assertRaises(FileExistsError):
                save_collection(path, "Other", [], create=True)
            self.assertEqual(load_collection(path)["videos"], videos)
            self.assertEqual(load_collection(path)["embedding_model"], "2b")
            save_collection(path, "Travel", [])
            self.assertEqual(load_collection(path)["videos"], [])
            with self.assertRaises(ValueError):
                save_collection(path, "Travel", videos, embedding_model="peav")
            path.write_text(json.dumps({"version": 1, "name": "legacy", "videos": []}))
            self.assertEqual(load_collection(path)["embedding_model"], "2b")
            path.write_text(json.dumps({"version": 1, "name": "bad", "videos": [], "embedding_model": "unknown"}))
            with self.assertRaises(ValueError):
                load_collection(path)
            path.write_text(json.dumps({"version": 1, "name": "x", "videos": ["relative.mp4"]}))
            with self.assertRaises(ValueError):
                load_collection(path)



if __name__ == "__main__":
    unittest.main()
