import importlib.util
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HAS_DEPS = all(importlib.util.find_spec(name) for name in (
    "PySide6", "qdrant_client", "torch", "faster_whisper", "transformers", "qwen_vl_utils",
))


@unittest.skipUnless(HAS_DEPS, "PySide6, Qdrant and model dependencies are required")
class SearchUiTests(unittest.TestCase):
    def test_mode_selector_defaults_to_fast(self):
        from PySide6.QtWidgets import QApplication, QMainWindow
        from ui.main import create_search_mode_menu
        from ui.ui_main_window import Ui_MomentSearch

        app = QApplication.instance() or QApplication([])
        window = QMainWindow()
        ui = Ui_MomentSearch()
        ui.setupUi(window)
        group = create_search_mode_menu(ui.searchModeButton)
        self.assertEqual(ui.searchModeButton.text(), "Mode")
        self.assertEqual([action.text() for action in group.actions()], ["Fast", "Deep"])
        self.assertEqual(group.checkedAction().data(), "fast")
        group.actions()[1].trigger()
        self.assertEqual(group.checkedAction().data(), "deep")
        self.assertEqual(ui.searchModeButton.text(), "Mode")
        self.assertIsNotNone(app)

    def test_fast_results_display_clip_start_and_link_without_answer(self):
        from PySide6.QtWidgets import QApplication, QTextBrowser
        from ui.main import MainWindow

        app = QApplication.instance() or QApplication([])
        view = QTextBrowser()
        window = SimpleNamespace(ui=SimpleNamespace(conversationView=view), hide_search_indicator=lambda: None,
                                 _search_paths={"video": "/tmp/example.mp4"},
                                 _result_links={}, format_time=MainWindow.format_time)
        MainWindow.search_result(window, [{"video_id": "video", "start": 30, "end": 34, "score": 0.8123},
                                          {"video_id": "video", "start": 40, "end": 45, "score": 0.9,
                                           "rerank_score": -0.25}], "")
        self.assertIn("Answer", view.toPlainText())
        self.assertIn("1. example.mp4 - 00:30, Score: 0.81", view.toPlainText())
        self.assertIn("2. example.mp4 - 00:40, Rerank score: -0.25", view.toPlainText())
        self.assertNotIn("00:34", view.toPlainText())
        self.assertTrue(view.document().firstBlock().text().startswith("\u2028Answer"))
        self.assertEqual(window._result_links["0"], ("/tmp/example.mp4", 30))
        self.assertIsNotNone(app)

    def test_deep_answer_has_spaced_references_heading(self):
        from PySide6.QtWidgets import QApplication, QTextBrowser
        from ui.main import MainWindow

        app = QApplication.instance() or QApplication([])
        view = QTextBrowser()
        window = SimpleNamespace(ui=SimpleNamespace(conversationView=view), hide_search_indicator=lambda: None,
                                 _search_paths={"video": "/tmp/example.mp4"},
                                 _result_links={}, format_time=MainWindow.format_time)
        result = {"status": "found", "answer": "A scene appears.",
                  "evidence": [{"source_id": 1, "explanation": "The scene is visible.", "estimated_time": 32.5}],
                  "sources": [{"source_id": 1, "video_id": "video", "start": 30, "end": 34}]}
        MainWindow.search_result(window, result, "")
        self.assertIn("Answer\nA scene appears.", view.toPlainText())
        self.assertIn("References\n", view.toPlainText())
        self.assertIn("[1] Video: example.mp4\nScene: 00:30–00:34, Moment: ~00:32\n\nThe scene is visible.", view.toPlainText())
        self.assertTrue(view.document().findBlockByNumber(1).text().startswith("\u2028References"))
        self.assertEqual(window._result_links["0"], ("/tmp/example.mp4", 32.5))
        view.clear()
        MainWindow.search_result(window, {"status": "insufficient_evidence", "answer": "No match.",
                                          "evidence": [], "sources": []}, "")
        self.assertIn("References\nNo supporting references were identified.", view.toPlainText())
        self.assertIsNotNone(app)

    def test_answer_spacing_follows_the_question_box(self):
        from PySide6.QtWidgets import QApplication, QTextBrowser
        from ui.main import MainWindow

        app = QApplication.instance() or QApplication([])
        view = QTextBrowser()
        view.append('<table align="right" width="80%" cellspacing="0" cellpadding="8" bgcolor="#e6eef7">'
                    '<tr><td><b>You</b><br>Find a scene</td></tr></table>')
        window = SimpleNamespace(ui=SimpleNamespace(conversationView=view), hide_search_indicator=lambda: None,
                                 _search_paths={"video": "/tmp/example.mp4"},
                                 _result_links={}, format_time=MainWindow.format_time)
        MainWindow.search_result(window, [{"video_id": "video", "start": 30, "end": 34, "score": 0.8}], "")
        self.assertTrue(view.document().lastBlock().text().startswith("\u2028Answer"))
        self.assertIsNotNone(app)

    def test_reference_seek_waits_for_first_frame_preview(self):
        from ui.main import MainWindow

        player = MagicMock()
        player.isSeekable.return_value = True
        window = SimpleNamespace(_pending_seek=("video.mp4", 32500), video_path="video.mp4",
                                 _loaded_video_path="video.mp4", preview_pending=True,
                                 player=player, seek_timer=MagicMock(),
                                 ui=SimpleNamespace(videoContainer=MagicMock(), emptyState=MagicMock()),
                                 show_playback_controls=MagicMock(), statusBar=MagicMock())
        window.cancel_preview = lambda: setattr(window, "preview_pending", False)
        window.apply_pending_seek = lambda: MainWindow.apply_pending_seek(window)
        window.apply_pending_seek()
        player.setPosition.assert_not_called()
        frame = MagicMock()
        frame.isValid.return_value = True
        MainWindow.show_video_frame(window, frame)
        player.pause.assert_called_once()
        player.setPosition.assert_called_once_with(32500)
        self.assertIsNone(window._pending_seek)

    def test_preview_stays_muted_until_user_starts_playback(self):
        from PySide6.QtMultimedia import QMediaPlayer
        from ui.main import MainWindow

        audio = MagicMock()
        audio.isMuted.return_value = False
        player = MagicMock()
        player.playbackState.return_value = QMediaPlayer.PlaybackState.PausedState
        window = SimpleNamespace(audio_output=audio, player=player, preview_audio_held=False,
                                 preview_was_muted=False, preview_pending=True, preview_timer=MagicMock(),
                                 video_path="/tmp/video.mp4", _loaded_video_path="/tmp/video.mp4",
                                 update_volume_icon=MagicMock())
        window.release_preview_audio = lambda: MainWindow.release_preview_audio(window)
        MainWindow.hold_preview_audio(window)
        MainWindow.cancel_preview(window)
        audio.setMuted.assert_called_once_with(True)
        MainWindow.toggle_playback(window)
        audio.setMuted.assert_called_with(False)
        player.play.assert_called_once()

    def test_preview_preserves_a_users_existing_mute_choice(self):
        from PySide6.QtMultimedia import QMediaPlayer
        from ui.main import MainWindow

        audio = MagicMock()
        audio.isMuted.return_value = True
        player = MagicMock()
        player.playbackState.return_value = QMediaPlayer.PlaybackState.PausedState
        window = SimpleNamespace(audio_output=audio, player=player, preview_audio_held=False,
                                 preview_was_muted=False, update_volume_icon=MagicMock())
        window.release_preview_audio = lambda: MainWindow.release_preview_audio(window)
        MainWindow.hold_preview_audio(window)
        MainWindow.toggle_playback(window)
        self.assertEqual([call.args[0] for call in audio.setMuted.call_args_list], [True, True])

    def test_repeated_loaded_status_does_not_restart_preview(self):
        from PySide6.QtMultimedia import QMediaPlayer
        from ui.main import MainWindow

        window = SimpleNamespace(_loaded_video_path="video.mp4", video_path="video.mp4", player=MagicMock())
        MainWindow.update_media_status(window, QMediaPlayer.MediaStatus.LoadedMedia)
        window.player.play.assert_not_called()

    def test_loaded_event_for_previous_video_does_not_start_new_preview(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtMultimedia import QMediaPlayer
        from ui.main import MainWindow

        player = MagicMock()
        player.source.return_value = QUrl.fromLocalFile("/tmp/old.mp4")
        window = SimpleNamespace(_loaded_video_path=None, video_path="/tmp/new.mp4", player=player)
        MainWindow.update_media_status(window, QMediaPlayer.MediaStatus.LoadedMedia)
        player.play.assert_not_called()
        self.assertIsNone(window._loaded_video_path)

    def test_first_valid_frame_replaces_loading_message(self):
        from ui.main import MainWindow

        window = SimpleNamespace(video_path="video.mp4", _loaded_video_path="video.mp4", preview_pending=False,
                                 ui=SimpleNamespace(emptyState=MagicMock(), videoContainer=MagicMock()))
        frame = MagicMock()
        frame.isValid.return_value = True
        MainWindow.show_video_frame(window, frame)
        window.ui.emptyState.hide.assert_called_once()
        window.ui.videoContainer.show.assert_called_once()

    def test_old_frame_does_not_replace_new_videos_loading_message(self):
        from ui.main import MainWindow

        window = SimpleNamespace(video_path="new.mp4", _loaded_video_path="old.mp4", preview_pending=False,
                                 ui=SimpleNamespace(emptyState=MagicMock(), videoContainer=MagicMock()))
        frame = MagicMock()
        frame.isValid.return_value = True
        MainWindow.show_video_frame(window, frame)
        window.ui.emptyState.hide.assert_not_called()
        window.ui.videoContainer.show.assert_not_called()

    def test_fast_mode_uses_candidate_limit_without_answer_generation(self):
        from ui.searching import search_videos

        with patch("search_engine.WeMMSearch") as engine:
            engine.return_value._query_text.return_value = "spoken query"
            engine.return_value.search.return_value = [{"rank": n} for n in range(4)]
            result = search_videos("", ["one"], "db", {"mode": "fast", "limit": 2}, audio="query.wav")
            self.assertEqual(len(result), 2)
            engine.return_value._query_text.assert_called_once_with("", "query.wav")
            engine.return_value.search.assert_called_once_with("spoken query", limit=2, video_ids=["one"], image=None, video=None)
            engine.return_value.answer.assert_not_called()
            engine.return_value.close.assert_called_once()

    def test_fast_mode_reranks_a_wider_pool_before_limiting_results(self):
        from ui.searching import search_videos

        candidates = [{"rank": n} for n in range(5)]
        with patch("search_engine.WeMMSearch") as engine, patch("video_reranking.rerank_candidates") as rerank:
            cache = MagicMock()
            engine.return_value._query_text.return_value = "scene"
            engine.return_value.search.return_value = candidates
            rerank.side_effect = lambda *args, **kwargs: (cache.release.assert_called_once() or list(reversed(candidates)))
            result = search_videos("scene", ["one"], "db", {"mode": "fast", "limit": 4, "reranking": True}, embedding_cache=cache)
            self.assertEqual(result, list(reversed(candidates))[:4])
            self.assertEqual(engine.return_value.search.call_args.kwargs["limit"], 10)
            rerank.assert_called_once_with("scene", candidates, image=None, video=None)
            engine.return_value.answer.assert_not_called()

    def test_search_worker_closes_engine_after_failure(self):
        from ui.searching import search_videos

        with patch("search_engine.WeMMSearch") as engine:
            engine.return_value.answer.side_effect = RuntimeError("search failed")
            with self.assertRaisesRegex(RuntimeError, "search failed"):
                search_videos("boat", ["one", "two"], "db")
            engine.return_value.answer.assert_called_once_with("boat", video_ids=["one", "two"])
            engine.return_value.close.assert_called_once()

    def test_search_options_are_forwarded_to_answer(self):
        from ui.searching import search_videos

        options = {"limit": 4, "max_video_resolution": 800, "video_fps": 1, "thinking": True}
        with patch("search_engine.WeMMSearch") as engine:
            search_videos("boat", ["one", "two"], "db", options)
            engine.return_value.answer.assert_called_once_with(
                "boat", video_ids=["one", "two"], limit=4, max_video_resolution=800, video_fps=1, thinking=True,
            )
            engine.return_value.search.assert_not_called()
            engine.return_value.close.assert_called_once()



    def test_media_attachments_are_forwarded_to_answer(self):
        from ui.searching import search_videos

        options = {"limit": 4}
        media = {"image": "reference.png", "video": "query.mp4", "audio": "spoken.wav"}
        with patch("search_engine.WeMMSearch") as engine:
            search_videos("", ["one"], "db", options, **media)
            engine.return_value.answer.assert_called_once_with(
                "", video_ids=["one"], limit=4, thinking=False, **media,
            )
            engine.return_value.close.assert_called_once()



if __name__ == "__main__":
    unittest.main()
