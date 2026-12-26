"""Checks for the desktop's reusable embedding model."""

import unittest
from threading import Event
from unittest.mock import MagicMock, patch

from ui.embedding_cache import EmbeddingCache, EmbeddingLoadWorker


class EmbeddingCacheTests(unittest.TestCase):
    def test_window_preloads_in_background_and_releases_on_close(self):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QEvent, QPoint, Qt
        from PySide6.QtGui import QKeyEvent
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication
        from ui.main import MainWindow

        app = QApplication.instance() or QApplication([])
        with patch("ui.main.EmbeddingCache") as cache_class, \
             patch("ui.main.QAudioOutput") as audio_class, patch("ui.main.QMediaPlayer"), \
             patch.object(MainWindow, "populate_collections"), \
             patch.object(MainWindow, "update_recent_collections"):
            ready = Event()
            cache_class.return_value.get.side_effect = lambda: ready.wait(3)
            audio_class.return_value.isMuted.return_value = False
            window = MainWindow()
            self.assertTrue(window.ui.sendButton.text() == "" and not window.ui.sendButton.icon().isNull())
            self.assertEqual(window.ui.sendButton.accessibleName(), "Send question")
            self.assertEqual((window.ui.sendButton.minimumWidth(), window.ui.sendButton.minimumHeight()), (32, 32))
            audio_class.return_value.setVolume.assert_called_with(1.0)
            window.ui.volumeSlider.setValue(35)
            audio_class.return_value.setVolume.assert_called_with(0.35)
            self.assertEqual(window._preload_indicator.text(), "Preparing AI.")
            self.assertFalse(window._preload_indicator.isHidden())
            self.assertTrue(window._preload_indicator_timer.isActive())
            initial_x = window._preload_indicator.x()
            window.animate_preload_indicator()
            self.assertEqual(window._preload_indicator.text(), "Preparing AI..")
            self.assertEqual(window._preload_indicator.x(), initial_x)
            window.collection_path = "/tmp/example.json"
            window.scoped_video_paths = MagicMock(return_value={"video": "/tmp/example.mp4"})
            window.ui.questionInput.setPlainText("Find a scene")
            self.assertFalse(window.ui.sendButton.isEnabled())
            window.show()
            window.resize(1100, 750)
            window.ui.questionInput.setFocus()
            window.ui.videoContainer.show()
            window.ui.playbackControls.show()
            window.resize_video()
            QTest.qWait(20)
            self.assertTrue(window.ui.volumePopup.isHidden())
            self.assertEqual(window.ui.volumeSlider.orientation(), Qt.Orientation.Vertical)
            controls_before = (window.ui.seekSlider.geometry(), window.ui.timeLabel.geometry())
            with patch.object(window.ui.volumeControl, "underMouse", return_value=False), \
                 patch.object(window.ui.volumePopup, "underMouse", return_value=False):
                QApplication.sendEvent(window.ui.volumeControl, QEvent(QEvent.Type.Enter))
                self.assertFalse(window.ui.volumePopup.isHidden())
                self.assertTrue(window.ui.volumePopup.isWindow())
                anchor = window.ui.volumeButton.mapToGlobal(QPoint(0, window.ui.volumeButton.height()))
                screen = window.ui.volumeButton.screen().availableGeometry()
                if anchor.y() + window.ui.volumePopup.height() <= screen.bottom() + 1:
                    self.assertEqual(window.ui.volumePopup.y(), anchor.y())
                self.assertEqual(controls_before, (window.ui.seekSlider.geometry(), window.ui.timeLabel.geometry()))
                QApplication.sendEvent(window.ui.volumeControl, QEvent(QEvent.Type.Leave))
                QApplication.sendEvent(window.ui.volumePopup, QEvent(QEvent.Type.Enter))
                QTest.qWait(220)
                self.assertFalse(window.ui.volumePopup.isHidden())
                QTest.mouseClick(window.ui.volumeSlider, Qt.MouseButton.LeftButton,
                                 pos=QPoint(window.ui.volumeSlider.width() // 2, 3))
                self.assertGreater(window.ui.volumeSlider.value(), 35)
                button_pos = window.ui.volumeButton.mapTo(window, window.ui.volumeButton.rect().center())
                QTest.mouseClick(window.windowHandle(), Qt.MouseButton.LeftButton, pos=button_pos)
                audio_class.return_value.setMuted.assert_called_with(True)
                volume = window.ui.volumeSlider.value()
                QApplication.sendEvent(window.ui.volumeButton,
                                       QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier))
                self.assertEqual(window.ui.volumeSlider.value(), volume - 5)
                QApplication.sendEvent(window.ui.volumePopup, QEvent(QEvent.Type.Leave))
                QTest.qWait(220)
                self.assertTrue(window.ui.volumePopup.isHidden())
            viewport = window.ui.conversationView.viewport()
            self.assertAlmostEqual(window._preload_indicator.geometry().center().x(), viewport.rect().center().x(), delta=1)
            self.assertEqual(window._preload_indicator.height(), viewport.height())
            ready.set()
            for _ in range(100):
                if window._preload_worker is None:
                    break
                QTest.qWait(10)
            self.assertIsNone(window._preload_worker)
            self.assertTrue(window._preload_indicator.isHidden())
            self.assertFalse(window._preload_indicator_timer.isActive())
            self.assertTrue(window.ui.sendButton.isEnabled())
            cache_class.return_value.get.assert_called_once()
            window.close()
            cache_class.return_value.release.assert_called_once()
        self.assertIsNotNone(app)

    def test_reuses_model_until_released(self):
        cache = EmbeddingCache()
        with patch("multimodal_embedding.WeMMEmbedder") as factory:
            first = cache.get()
            self.assertIs(cache.get(), first)
            factory.assert_called_once()
            cache.release()
            first.flush.assert_called_once()
            cache.get()
            self.assertEqual(factory.call_count, 2)

    def test_worker_records_load_errors(self):
        cache = MagicMock()
        cache.get.side_effect = RuntimeError("model unavailable")
        worker = EmbeddingLoadWorker(cache)
        worker.run()
        self.assertEqual(worker.error, "model unavailable")

