import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from video_utils import hash_video, load_video


class VideoUtilsTests(unittest.TestCase):
    def test_hash_video_reads_full_file_and_depends_on_contents(self):
        with tempfile.TemporaryDirectory() as temp:
            first = Path(temp) / "first.mp4"
            second = Path(temp) / "second.mp4"
            contents = b"video" * 300_000  # Larger than one hash block.
            first.write_bytes(contents)
            second.write_bytes(contents)
            expected = hashlib.sha256(contents).hexdigest()
            self.assertEqual(hash_video(first), expected)
            self.assertEqual(hash_video(str(second)), expected)
            second.write_bytes(b"different video")
            self.assertNotEqual(hash_video(second), expected)

    def test_load_video_adds_id_only_when_requested(self):
        with tempfile.TemporaryDirectory() as temp:
            video = Path(temp) / "video.mp4"
            video.write_bytes(b"video contents")
            probe = subprocess.CompletedProcess([], 0, json.dumps({
                "format": {"duration": "4.5"},
                "streams": [{"codec_type": "video", "r_frame_rate": "30/1"}],
            }))
            with patch("video_utils.subprocess.run", return_value=probe), \
                 patch("video_utils.hash_video", wraps=hash_video) as hash_file:
                metadata = load_video(video)
                self.assertNotIn("video_id", metadata)
                hash_file.assert_not_called()

                with_id = load_video(video, include_video_id=True)
                self.assertEqual(with_id["video_id"], hashlib.sha256(b"video contents").hexdigest())
                self.assertEqual({key: value for key, value in with_id.items() if key != "video_id"}, metadata)
                hash_file.assert_called_once_with(video.resolve())


if __name__ == "__main__":
    unittest.main()
