import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from subtitle_extraction import SubtitleExtractor


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg is not installed")
class SubtitleExtractionTests(unittest.TestCase):
    def test_embedded_subtitles(self):
        extract_subtitles = SubtitleExtractor().extract
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            first = root / "first.srt"
            second = root / "second.srt"
            video = root / "video.mkv"
            first.write_text(
                "1\n00:00:00,500 --> 00:00:01,750\n<i>Welcome to Stockholm.</i>\n\n"
                "2\n00:00:02,000 --> 00:00:03,500\nA boat\non the water.\n", encoding="utf-8"
            )
            second.write_text("1\n00:00:01,000 --> 00:00:02,000\nHej världen!\n", encoding="utf-8")
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=16x16:r=1:d=4",
                "-i", str(first), "-i", str(second), "-map", "0:v", "-map", "1:s", "-map", "2:s",
                "-c:v", "mpeg4", "-c:s", "srt", "-metadata:s:s:0", "language=eng",
                "-metadata:s:s:1", "language=swe", str(video),
            ], check=True, capture_output=True)

            self.assertEqual(extract_subtitles(str(video)), [
                {"start": 0.5, "end": 1.75, "text": "Welcome to Stockholm."},
                {"start": 2.0, "end": 3.5, "text": "A boat on the water."},
            ])
            self.assertEqual(extract_subtitles(str(video), timestamps=False),
                             "Welcome to Stockholm. A boat on the water.")
            self.assertEqual(extract_subtitles(str(video), stream_index=1), [
                {"start": 1.0, "end": 2.0, "text": "Hej världen!"},
            ])
            self.assertEqual(SubtitleExtractor(language="SWE").extract(str(video)), [
                {"start": 1.0, "end": 2.0, "text": "Hej världen!"},
            ])
            self.assertEqual(SubtitleExtractor(stream_index=1).extract(str(video)), [
                {"start": 1.0, "end": 2.0, "text": "Hej världen!"},
            ])
            with self.assertRaisesRegex(ValueError, "language: fra"):
                SubtitleExtractor(language="fra").extract(str(video))
            with self.assertRaisesRegex(ValueError, "does not exist"):
                SubtitleExtractor(stream_index=1, language="swe").extract(str(video))
            with self.assertRaisesRegex(ValueError, "does not exist"):
                extract_subtitles(str(video), stream_index=2)
            with self.assertRaises(ValueError):
                extract_subtitles(str(video), stream_index=-1)

            silent = root / "no_subtitles.mkv"
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=16x16:r=1:d=1",
                "-c:v", "mpeg4", str(silent),
            ], check=True, capture_output=True)
            self.assertEqual(extract_subtitles(str(silent)), [])
            self.assertEqual(extract_subtitles(str(silent), timestamps=False), "")


if __name__ == "__main__":
    unittest.main()
