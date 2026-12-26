"""Transcribe video audio or a spoken search query with faster-whisper."""

import argparse
import json
import logging
import time
from typing import Union

from config import HF_HUB_OFFLINE

import ctranslate2
from faster_whisper import WhisperModel

logger = logging.getLogger(__name__)


class Transcriber:
    """Load Whisper once and transcribe video or query audio."""

    def __init__(self, model_size: str = "small", device: str = "auto"):
        """Load the speech recognition model.

        Args:
            model_size: Whisper model name or local model path.
            device: "auto", "cpu", or "cuda". Defaults to automatic selection.
        """
        if device == "auto":
            device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        compute_type = "bfloat16" if device == "cuda" else "float32"
        self.model = WhisperModel(model_size, device=device, compute_type=compute_type,
                                  local_files_only=HF_HUB_OFFLINE)

    def transcribe(self, audio_path: str, vad_filter: bool = False,
                   timestamps: bool = True) -> Union[list[dict], str]:
        """Transcribe an audio or video file.

        Args:
            audio_path: Path to the audio or video file.
            vad_filter: Whether to filter out non-speech regions. Defaults to False.
            timestamps: Return timestamped segments when True, or text when False.

        Returns:
            A list of timestamped speech segments, or the full transcript as text.
        """
        # Transcribe the input and collect timestamped speech segments.
        start_time = time.perf_counter()
        segments, _ = self.model.transcribe(audio_path, vad_filter=vad_filter)
        result = [
            {"start": segment.start, "end": segment.end, "text": segment.text.strip()}
            for segment in segments
        ]
        logger.info("Transcribed %s in %.2f seconds", audio_path, time.perf_counter() - start_time)
        if timestamps:
            return result
        return " ".join(segment["text"] for segment in result)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Choose a video or audio file to transcribe.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="chunks/chunk_0000.mp4", help="Path to a video or audio file (default: chunks/chunk_0000.mp4)")
    parser.add_argument("--vad-filter", action="store_true", help="Filter out non-speech regions")
    parser.add_argument("--text-only", action="store_true", help="Print text without timestamps")
    parser.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto", help="Processing device (default: auto)")
    args = parser.parse_args()

    # Load the model and print the transcription.
    transcriber = Transcriber(device=args.device)
    result = transcriber.transcribe(args.input, vad_filter=args.vad_filter, timestamps=not args.text_only)
    print(result if args.text_only else json.dumps(result, indent=2, ensure_ascii=False))
