import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from ui.search_settings import SearchSettingsDialog, read_search_settings


class SearchSettingsTests(unittest.TestCase):
    def test_defaults_old_settings_and_dialog_persistence(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as temp:
            settings = QSettings(str(Path(temp) / "settings.ini"), QSettings.Format.IniFormat)
            self.assertEqual(read_search_settings(settings), {"scope": "collection", "limit": 4, "max_video_resolution": 800, "video_fps": 2, "thinking": False, "reranking": False})
            settings.setValue("search/answer_model", "wemm")
            settings.setValue("search/rerank", True)
            settings.setValue("search/mode", "text")
            settings.setValue("search/limit", 10)
            settings.setValue("search/video_fps", 99)
            self.assertEqual(read_search_settings(settings), {"scope": "collection", "limit": 4, "max_video_resolution": 800, "video_fps": 2, "thinking": False, "reranking": False})
            dialog = SearchSettingsDialog(settings)
            dialog.ui.searchScopeComboBox.setCurrentIndex(1)
            dialog.ui.resultLimitSpinBox.setValue(2)
            dialog.ui.videoFpsComboBox.setCurrentIndex(0)
            dialog.ui.thinkingCheckBox.setChecked(True)
            dialog.ui.rerankingCheckBox.setChecked(True)
            dialog.accept()
            self.assertEqual(read_search_settings(settings), {"scope": "current_video", "limit": 2, "max_video_resolution": 800, "video_fps": 1, "thinking": True, "reranking": True})
        self.assertIsNotNone(app)
