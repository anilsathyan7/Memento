"""Detect video shot boundaries with TransNetV2."""

import argparse
from contextlib import redirect_stdout
import gc
import json
import logging
import subprocess
import sys
import time

import torch
from transnetv2_pytorch import TransNetV2

from config import DEFAULT_VIDEO
from video_utils import load_video

logger = logging.getLogger(__name__)


def detect_scenes(video_path: str, threshold: float = 0.5, device: str = "auto",
                  show_progress: bool = False) -> dict:
    """Detect shots in a video and return their source timestamps.

    Args:
        video_path: Path to the video to analyze.
        threshold: Shot boundary threshold between 0 and 1.
        device: "auto", "cpu", or "cuda".
        show_progress: Show frame extraction and detection progress on stderr.

    Returns:
        The video path, frame rate, shot count and shot metadata.

    TransNetV2 changes process-wide random and PyTorch settings when loaded.
    Run the standalone command to isolate these settings from other models.
    """
    # Validate the threshold and requested device before loading the model.
    if not 0 <= threshold <= 1:
        raise ValueError("Threshold must be between 0 and 1")
    if device not in ("auto", "cpu", "cuda"):
        raise ValueError("Device must be auto, cpu or cuda")
    if device == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA was requested but is not available")

    # Read the video metadata and require a valid frame rate for timestamps.
    video = load_video(video_path)
    path = video["path"]
    fps = video["fps"]
    if fps is None:
        raise ValueError(f"No valid video frame rate found: {path}")

    # Load the detector's bundled pretrained weights.
    start_time = time.perf_counter()
    model = TransNetV2(device=device).eval()
    logger.info("Loaded scene detector on %s", model.device)

    try:
        # Predict transitions and convert them to shot boundaries.
        with torch.inference_mode():
            if show_progress:
                # The detector prints extraction status to stdout; keep JSON output clean.
                with redirect_stdout(sys.stderr):
                    _, predictions, _ = model.predict_video(str(path), quiet=False)
            else:
                _, predictions, _ = model.predict_video(str(path), quiet=True)
            scenes = model.predictions_to_scenes_with_data(predictions, fps=fps, threshold=threshold)

        # Return numeric timestamps and label the transition probability clearly.
        for scene in scenes:
            scene["start_time"] = float(scene["start_time"])
            scene["end_time"] = float(scene["end_time"])
            scene["max_transition_probability"] = scene.pop("probability")
            
        logger.info("Detected %d shots in %s in %.2f seconds", len(scenes), path,
                    time.perf_counter() - start_time)
        return {"video_path": str(path), "fps": fps, "total_scenes": len(scenes), "scenes": scenes}
    finally:
        # Release the temporary model and unused GPU memory.
        del model
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Choose a video and detection settings.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", nargs="?", default=DEFAULT_VIDEO,
                        help=f"Path to the video (default: {DEFAULT_VIDEO})")
    parser.add_argument("--threshold", type=float, default=0.5, help="Shot boundary threshold (default: 0.5)")
    parser.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto")
    args = parser.parse_args()

    # Detect shots and print their source timestamps.
    try:
        print(json.dumps(detect_scenes(args.video, threshold=args.threshold, device=args.device), indent=2))
    except (ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Scene detection failed: {error}", file=sys.stderr)
        sys.exit(1)
