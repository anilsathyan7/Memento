import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from ui.chunking_settings import ChunkingSettingsDialog, read_chunking_settings


class ChunkingSettingsTests(unittest.TestCase):
    def test_overlap_persists_and_invalid_old_values_are_clamped(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as temp:
            settings = QSettings(str(Path(temp) / "settings.ini"), QSettings.Format.IniFormat)
            settings.setValue("chunking/mode", "pyscene")
            settings.setValue("chunking/overlap", 100)
            self.assertEqual(read_chunking_settings(settings), {"overlap": 29, "max_duration": 30})
            dialog = ChunkingSettingsDialog(settings)
            dialog.max_duration_spin.setValue(12)
            self.assertEqual(dialog.overlap_spin.maximum(), 11)
            self.assertEqual(dialog.overlap_spin.value(), 11)
            dialog.overlap_spin.setValue(5)
            dialog.accept()
            self.assertEqual(read_chunking_settings(settings), {"overlap": 5, "max_duration": 12})
        self.assertIsNotNone(app)
