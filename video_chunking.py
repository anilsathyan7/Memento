"""Split a video into overlapping clips and return their source timestamps."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import logging
import math
import multiprocessing
from pathlib import Path
import subprocess
import sys

from tqdm import tqdm

from config import (CHUNK_CRF, CHUNK_FORMAT, CHUNK_FPS, CHUNK_HEIGHT, CHUNK_PRESET, DEFAULT_VIDEO,
                    SCENE_MAX_DURATION, SCENE_MIN_DURATION)
from scene_detection import detect_scenes
from video_utils import load_video

logger = logging.getLogger(__name__)


def scene_intervals(video_path, duration: float, overlap: int = 2,
                    min_duration: float = SCENE_MIN_DURATION,
                    max_duration: float = SCENE_MAX_DURATION,
                    show_progress: bool = False) -> list[tuple[float, float]]:
    """Detect, merge and split shots into scene-based intervals for the whole video.

    Args:
        video_path: Path to the source video.
        duration: Source video duration in seconds.
        overlap: Overlap between windows from a long interval, in seconds.
        min_duration: Minimum interval duration when the video is long enough.
        max_duration: Maximum interval duration.
        show_progress: Show scene detection progress on stderr.

    Returns:
        list[tuple[float, float]]: Start and end times in seconds for each
        interval in the source video.
    """
    # Validate the interval duration limits and overlap.
    if (not math.isfinite(min_duration) or not math.isfinite(max_duration)
            or min_duration <= 0 or min_duration > max_duration):
        raise ValueError("Scene durations must be finite and positive, with minimum no greater than maximum")
    if not math.isfinite(overlap) or overlap < 0 or overlap >= max_duration:
        raise ValueError("Overlap must be non-negative and smaller than the maximum scene duration")
    logger.info("Detecting shots in %s (frame extraction may take a while)", video_path)

    # 1. Detect shots in a separate process and validate the results.
    with ProcessPoolExecutor(max_workers=1, mp_context=multiprocessing.get_context("spawn")) as executor:
        data = executor.submit(detect_scenes, str(video_path), show_progress=show_progress).result()
    fps = float(data["fps"])
    scenes = data["scenes"]
    if not math.isfinite(fps) or fps <= 0 or not scenes:
        raise ValueError("Scene detection returned no usable shots or frame rate")

    # Use shot starts as boundaries to cover transitions and the full video.
    starts = [int(scene["start_frame"]) / fps for scene in scenes]
    if any(not math.isfinite(start) or start < 0 or start >= duration for start in starts):
        raise ValueError("Scene detection returned an invalid shot boundary")
    if any(a >= b for a, b in zip(starts, starts[1:])):
        raise ValueError("Scene detection returned unordered shot boundaries")
    boundaries = [0.0] + [start for start in starts if start > 0] + [duration]

    # 2. Combine very short shots with neighbors to avoid unusably short clips.
    intervals = []
    start = boundaries[0]
    for end in boundaries[1:]:
        if end - start >= min_duration:
            intervals.append((start, end))
            start = end
    if start < duration:
        if intervals:
            intervals[-1] = (intervals[-1][0], duration)
        else:
            intervals.append((start, duration))

    # 3. Split long intervals, keeping overlap within each interval.
    windows = []
    step = max_duration - overlap
    for interval_start, interval_end in intervals:
        length = interval_end - interval_start
        count = max(1, math.ceil((length - max_duration) / step) + 1)
        for index in range(count):
            start = interval_start + index * step
            end = min(start + max_duration, interval_end)
            # Shift a short final window back to retain the minimum duration.
            if end - start < min_duration and length >= min_duration:
                start = end - min_duration
            windows.append((start, end))
            
    logger.info("Detected %d shots; prepared %d clip intervals", len(scenes), len(windows))
    return windows


def chunk_video(video_path, overlap: int = 2, output_dir=None,
                height: int = CHUNK_HEIGHT, preset: str = CHUNK_PRESET, show_progress: bool = False,
                fps: float = CHUNK_FPS, crf: int = CHUNK_CRF, container: str = CHUNK_FORMAT,
                max_duration: int = SCENE_MAX_DURATION) -> list[dict]:
    """Split a video into overlapping clips.

    Args:
        video_path: Path to the input video.
        overlap: Overlap between chunks in whole seconds.
        output_dir: New directory for clips. If None, return clips in memory.
        height: Output height in pixels. Defaults to 720; None keeps the original resolution.
        preset: libx264 encoding preset, such as "fast" or "veryfast".
        show_progress: Show progress while creating chunks.
        fps: Output frames per second; None keeps the source frame rate.
        crf: H.264 quality from 0 to 51; smaller values use more space.
        container: Output container, "mp4" or "mkv".
        max_duration: Maximum scene clip length in seconds.

    Returns:
        A list of dictionaries containing each clip's start and end times in
        the source video, and either its path or its encoded bytes as "data".
    """
    # 1. Validate the chunk length and overlap values.
    if max_duration < SCENE_MIN_DURATION:
        raise ValueError("Maximum scene duration must be at least the minimum scene duration")
    if overlap < 0 or overlap >= max_duration:
        raise ValueError("Overlap must be non-negative and smaller than the maximum scene duration")
    if height is not None and (height <= 0 or height % 2 != 0):
        raise ValueError("Height must be a positive even number")
    if fps is not None and (not math.isfinite(fps) or fps <= 0):
        raise ValueError("Frame rate must be a positive finite number")
    if not isinstance(crf, int) or not 0 <= crf <= 51:
        raise ValueError("CRF must be an integer between 0 and 51")
    if container not in ("mp4", "mkv"):
        raise ValueError("Container must be mp4 or mkv")

    # Get the source path and duration.
    video = load_video(video_path)
    video_path, duration = video["path"], video["duration"]

    # 2. Detect shots first so detection failures do not leave an output directory.
    windows = scene_intervals(video_path, duration, overlap, max_duration=max_duration,
                              show_progress=show_progress) if duration > 0 else []

    # Create an output directory only when saving clips.
    if output_dir is not None:
        output_dir = Path(output_dir).expanduser().resolve()
        output_dir.mkdir(parents=True, exist_ok=False)

    # 3. Encode each window, including any final shorter chunk.
    chunks = []
    for start, end in tqdm(windows, desc="Splitting video", unit="chunk", disable=not show_progress):

        # Build the ffmpeg command to extract the chunk.
        command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-n",
            "-ss", str(start), "-i", str(video_path), "-t", str(end - start),
            "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-preset", preset,
            "-crf", str(crf), "-pix_fmt", "yuv420p", "-c:a", "aac",
        ]
        filters = []
        if fps is not None:
            filters.append(f"fps={fps}:round=up")
        if height is not None:
            filters.append(f"scale=-2:{height}")
        if filters:
            command += ["-vf", ",".join(filters)]
        chunk = {"start": start, "end": end}

        # 4. Return encoded bytes in memory or save the clip to disk.
        if output_dir is None:
            if container == "mp4":
                command += ["-movflags", "frag_keyframe+empty_moov"]
            command += ["-f", "mp4" if container == "mp4" else "matroska", "pipe:1"]
            result = subprocess.run(command, check=True, stdout=subprocess.PIPE)
            chunk["data"] = result.stdout
        else:
            chunk_path = output_dir / f"chunk_{len(chunks):04d}.{container}"
            subprocess.run(command + [str(chunk_path)], check=True)
            chunk["path"] = str(chunk_path)
            
        # Record the chunk.
        chunks.append(chunk)
    return chunks


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    # Read the video path and chunking options from the command line.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video_path", nargs="?", default=DEFAULT_VIDEO,
                        help=f"Path to the input video (default: {DEFAULT_VIDEO})")
    parser.add_argument("--overlap", type=int, default=2, help="Overlap in seconds (default: 2)")
    parser.add_argument("--output-dir", help="Directory to save clips (default: keep in memory)")
    parser.add_argument("--height", type=int, default=CHUNK_HEIGHT, help=f"Output height in pixels (default: {CHUNK_HEIGHT})")
    parser.add_argument("--fps", type=float, default=CHUNK_FPS, help="Output FPS (default: source frame rate)")
    parser.add_argument("--format", dest="container", choices=["mp4", "mkv"], default=CHUNK_FORMAT,
                        help=f"Output container (default: {CHUNK_FORMAT})")
    parser.add_argument("--preset", default=CHUNK_PRESET, choices=["ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"], help=f"H.264 encoding preset (default: {CHUNK_PRESET})")
    parser.add_argument("--crf", type=int, default=CHUNK_CRF, help=f"H.264 quality from 0 to 51 (default: {CHUNK_CRF})")
    args = parser.parse_args()

    # Create the chunks and report any errors.
    try:
        chunks = chunk_video(args.video_path, args.overlap, args.output_dir,
                             height=args.height, preset=args.preset, fps=args.fps, crf=args.crf,
                             container=args.container, show_progress=True)
    except Exception as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)

    # Replace in-memory video bytes with their sizes before printing JSON.
    if args.output_dir is None:
        chunks = [{"start": c["start"], "end": c["end"], "size_bytes": len(c["data"])} for c in chunks]
    print(json.dumps(chunks, indent=2))


