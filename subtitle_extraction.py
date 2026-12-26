"""Extract timestamped text subtitles embedded in a video."""

import argparse
import json
import logging
import subprocess
import time
from typing import Union

import pysubs2

logger = logging.getLogger(__name__)


class SubtitleExtractor:
    """Extract embedded text subtitles using FFmpeg and pysubs2."""

    def __init__(self, stream_index: int = 0, language: str = None):
        """Set the preferred subtitle stream and language.

        Args:
            stream_index: Zero-based index among matching subtitle streams.
            language: Optional subtitle language tag, such as "eng" or "swe".
        """

        # Validate the stream index and optional language.
        if not isinstance(stream_index, int) or stream_index < 0:
            raise ValueError("Subtitle stream index must be a non-negative integer")
        if language is not None and not language.strip():
            raise ValueError("Subtitle language must not be empty")

        # Store the stream settings and normalize the language tag.
        self.stream_index = stream_index
        self.language = language.strip().lower() if language is not None else None

    def extract(self, video_path: str, stream_index: int = None,
                timestamps: bool = True) -> Union[list[dict], str]:
        """Extract a text subtitle stream from a video.

        Args:
            video_path: Path to the video file.
            stream_index: Override the configured index among matching streams.
            timestamps: Return timestamped segments when True, or text when False.

        Returns:
            A list of timestamped subtitle segments, or the joined subtitle text.
            Returns an empty list or string if the video has no subtitle streams.
        """

        # Use the configured stream index unless an override is provided.
        start_time = time.perf_counter()
        stream_index = self.stream_index if stream_index is None else stream_index
        if not isinstance(stream_index, int) or stream_index < 0:
            raise ValueError("Subtitle stream index must be a non-negative integer")

        # 1. Read the subtitle streams and their language tags.
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "s", "-show_entries",
             "stream=index:stream_tags=language", "-of", "json", str(video_path)],
            check=True, capture_output=True, text=True,
        )
        streams = json.loads(probe.stdout).get("streams", [])

        # Find and validate the requested subtitle stream.
        if not streams and stream_index == 0:
            logger.info("No subtitles found in %s (%.2f seconds)", video_path, time.perf_counter() - start_time)
            return [] if timestamps else ""
        matching = [stream for stream in streams
                    if self.language is None or stream.get("tags", {}).get("language", "").lower() == self.language]
        if self.language is not None and streams and not matching:
            raise ValueError(f"No subtitle stream found for language: {self.language}")
        if stream_index >= len(matching):
            raise ValueError(f"Subtitle stream {stream_index} does not exist")

        # Log the selected stream and its language.
        selected_index = matching[stream_index]["index"]
        selected_language = matching[stream_index].get("tags", {}).get("language", "unknown")
        logger.info("Selected subtitle stream %d (matching index %d, language: %s) in %s",
                    selected_index, stream_index, selected_language, video_path)

        # 2. Convert the selected text stream to SubRip without creating a file.
        try:
            result = subprocess.run(
                ["ffmpeg", "-v", "error", "-i", str(video_path), "-map", f"0:{selected_index}",
                 "-f", "srt", "pipe:1"],
                check=True, capture_output=True, text=True, encoding="utf-8",
            )
        except subprocess.CalledProcessError as error:
            raise ValueError(f"Could not extract text subtitles: {error.stderr.strip()}") from error

        # 3. Parse the subtitles into the same segment format as the transcriber.
        subtitles = pysubs2.SSAFile.from_string(result.stdout, format_="srt")
        segments = [
            {"start": subtitle.start / 1000, "end": subtitle.end / 1000,
             "text": " ".join(subtitle.plaintext.split())}
            for subtitle in subtitles
        ]
        logger.info("Extracted subtitles from %s in %.2f seconds", video_path, time.perf_counter() - start_time)

        # Return timestamped segments or joined subtitle text.
        if timestamps:
            return segments
        return " ".join(segment["text"] for segment in segments)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Choose a video and its embedded subtitle stream.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="chunks/chunk_0000.mp4", help="Path to a video file")
    parser.add_argument("--stream-index", type=int, default=0, help="Subtitle stream index (default: 0)")
    parser.add_argument("--language", help="Subtitle language tag, such as eng or swe")
    parser.add_argument("--text-only", action="store_true", help="Print text without timestamps")
    args = parser.parse_args()

    # Extract and print subtitle segments or joined text.
    extractor = SubtitleExtractor(stream_index=args.stream_index, language=args.language)
    result = extractor.extract(args.input, timestamps=not args.text_only)
    print(result if args.text_only else json.dumps(result, indent=2, ensure_ascii=False))
