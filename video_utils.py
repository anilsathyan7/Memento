"""Shared video path validation and metadata functions."""

from fractions import Fraction
import hashlib
import json
import logging
from pathlib import Path
import subprocess

logger = logging.getLogger(__name__)


def validate_video_path(video_path):
    """Resolve a video path and check that it points to a file.

    Args:
        video_path (str or pathlib.Path): Path to the video file.

    Returns:
        pathlib.Path: Expanded and resolved path to the video file.

    Raises:
        ValueError: If the resolved path is not a file.
    """
    source = Path(video_path).expanduser().resolve()
    if not source.is_file():
        raise ValueError(f"Video file not found: {source}")
    return source


def hash_video(video_path):
    """Calculate the SHA-256 content ID of a video file.

    Args:
        video_path (str or pathlib.Path): Path to the video file.

    Returns:
        str: Hexadecimal SHA-256 digest of the file contents.
    """
    logger.info("Hashing %s", video_path)
    digest = hashlib.sha256()
    with Path(video_path).expanduser().open("rb") as video_file:
        for block in iter(lambda: video_file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_video(video_path, include_video_id=False):
    """Read video metadata using ffprobe.

    Args:
        video_path (str or pathlib.Path): Path to the video file.
        include_video_id (bool): Include a SHA-256 content ID when True.
            Defaults to False because hashing reads the entire file.

    Returns:
        dict: Metadata with the resolved ``path``, ``duration`` in seconds,
        nominal ``fps`` (or None if unavailable), and a list of ``streams``.
        Includes ``video_id`` when requested.

    Raises:
        ValueError: If the video path is not a file.
        FileNotFoundError: If ffprobe is not available on PATH.
        subprocess.CalledProcessError: If ffprobe fails to read the file.
    """

    # 1. Resolve the path and check that the video file exists.
    video_path = validate_video_path(video_path)

    # 2. Read the duration and stream metadata with ffprobe.
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=index,codec_type,codec_name,r_frame_rate:format=duration", "-of", "json", str(video_path)],
        check=True, capture_output=True, text=True,
    )
    metadata = json.loads(probe.stdout)
    streams = metadata.get("streams", [])
    video_stream = next((stream for stream in streams if stream.get("codec_type") == "video"), {})

    # 3. Convert the frame rate and optionally add a content-based video ID.
    try:
        fps = float(Fraction(video_stream.get("r_frame_rate", "0/0")))
        if fps <= 0:
            fps = None
    except (TypeError, ValueError, ZeroDivisionError, OverflowError):
        fps = None
    video = {
        "path": video_path,
        "duration": float(metadata["format"]["duration"]),
        "fps": fps,
        "streams": streams,
    }

    # 4. Optionally compute a SHA-256 content ID for the video file.
    if include_video_id:
        video["video_id"] = hash_video(video_path)
    return video
