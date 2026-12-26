import json
import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scene_detection import detect_scenes
from video_chunking import chunk_video, load_video, scene_intervals


class ChunkVideoTests(unittest.TestCase):
    def test_load_video_reports_subtitle_streams(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "video.mp4"
            source.touch()
            streams = [{"index": 0, "codec_type": "video", "r_frame_rate": "30000/1001"}, {"index": 1, "codec_type": "subtitle", "codec_name": "mov_text"}]
            result = subprocess.CompletedProcess([], 0, json.dumps({"streams": streams, "format": {"duration": "4.5"}}))
            with patch("video_chunking.subprocess.run", return_value=result):
                video = load_video(source)
            self.assertEqual(video["streams"], streams)
            self.assertEqual(float(video["duration"]), 4.5)
            self.assertAlmostEqual(video["fps"], 30000 / 1001)

    def test_load_video_tolerates_missing_or_invalid_frame_rate(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "video.mp4"
            source.touch()
            for rate in (None, "0/0", "0/1", "invalid"):
                stream = {"codec_type": "video", "r_frame_rate": rate}
                result = subprocess.CompletedProcess([], 0, json.dumps({
                    "streams": [stream], "format": {"duration": "4"}
                }))
                with self.subTest(rate=rate), patch("video_chunking.subprocess.run", return_value=result):
                    self.assertIsNone(load_video(source)["fps"])







    def test_scene_boundaries_cover_transitions_and_merge_tiny_shots(self):
        data = {"fps": 10, "scenes": [{"start_frame": frame} for frame in (0, 30, 45, 350)]}
        with patch("video_chunking.ProcessPoolExecutor") as pool:
            pool.return_value.__enter__.return_value.submit.return_value.result.return_value = data
            self.assertEqual(scene_intervals("source.mp4", 40, min_duration=2, max_duration=20),
                             [(0, 3), (3, 23), (21, 35), (35, 40)])
        self.assertEqual(pool.call_args.kwargs["mp_context"].get_start_method(), "spawn")
        self.assertIs(pool.return_value.__enter__.return_value.submit.call_args.args[0],
                      detect_scenes)
        self.assertEqual(pool.return_value.__enter__.return_value.submit.call_args.args[1], "source.mp4")




    def test_auto_keeps_shots_up_to_twenty_seconds_and_avoids_tiny_tail(self):
        for duration, expected in [(1.5, [(0, 1.5)]), (15, [(0, 15)]), (20, [(0, 20)]),
                                   (20.5, [(0, 20), (18.5, 20.5)])]:
            with self.subTest(duration=duration), tempfile.TemporaryDirectory() as tmp:
                source = Path(tmp) / "video.mp4"
                source.touch()
                data = {"fps": 10, "scenes": [{"start_frame": 0}]}
                with patch("video_chunking.ProcessPoolExecutor") as pool:
                    pool.return_value.__enter__.return_value.submit.return_value.result.return_value = data
                    self.assertEqual(scene_intervals(source, duration, overlap=0,
                                                     min_duration=2, max_duration=20), expected)

    def test_auto_default_merges_below_three_and_splits_above_thirty(self):
        for frames, duration, expected in [
            ((0, 10, 20, 40), 40, [(0, 4), (4, 34), (32, 40)]),
            ((0,), 70, [(0, 30), (28, 58), (56, 70)]),
            ((0,), 2, [(0, 2)]),
        ]:
            data = {"fps": 10, "scenes": [{"start_frame": frame} for frame in frames]}
            with self.subTest(frames=frames), patch("video_chunking.ProcessPoolExecutor") as pool:
                pool.return_value.__enter__.return_value.submit.return_value.result.return_value = data
                self.assertEqual(scene_intervals("source.mp4", duration), expected)

    def test_invalid_detector_boundaries_fail_instead_of_silently_skipping_video(self):
        for frames in ([], [0, 30, 20], [0, 400]):
            data = {"fps": 10, "scenes": [{"start_frame": frame} for frame in frames]}
            with self.subTest(frames=frames), patch("video_chunking.ProcessPoolExecutor") as pool:
                pool.return_value.__enter__.return_value.submit.return_value.result.return_value = data
                with self.assertRaises(ValueError):
                    scene_intervals("source.mp4", 40)

    def test_scene_intervals_accept_custom_duration_limits(self):
        data = {"fps": 10, "scenes": [{"start_frame": frame} for frame in (0, 15, 100)]}
        with patch("video_chunking.ProcessPoolExecutor") as pool:
            pool.return_value.__enter__.return_value.submit.return_value.result.return_value = data
            intervals = scene_intervals("source.mp4", 20, overlap=2, min_duration=3, max_duration=8)
        self.assertEqual(intervals, [(0, 8), (6, 10), (10, 18), (16, 20)])

    def test_scene_intervals_reject_invalid_duration_limits(self):
        for options in ({"min_duration": 0}, {"min_duration": 31}, {"max_duration": 0},
                        {"max_duration": float("nan")}, {"min_duration": float("inf")},
                        {"max_duration": 2, "overlap": 2}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                scene_intervals("source.mp4", 20, **options)





if __name__ == "__main__":
    unittest.main()
