"""Describe images and video clips with Qwen3.5-4B FP8."""

import argparse
import gc
import logging
import time

from config import HF_HUB_OFFLINE, QWEN_VISION_MODEL

import torch
from transformers import AutoModelForImageTextToText, AutoProcessor
from transformers.video_utils import load_video
from tqdm import tqdm

logger = logging.getLogger(__name__)


class VisualDescriber:
    """Load a vision-language model and describe visual content."""

    def __init__(self, model_id: str = QWEN_VISION_MODEL, num_frames: int = 10):
        """Load the model and its processor.

        Args:
            model_id: Hugging Face model identifier or local model path.
            num_frames: Maximum number of frames to sample from a video.
        """
        if num_frames <= 0:
            raise ValueError("Number of video frames must be positive")
        self.num_frames = num_frames

        # Load the model using the same device and dtype settings as WeMM.
        dtype = torch.bfloat16 if torch.cuda.is_available() else torch.float32
        self.processor = AutoProcessor.from_pretrained(model_id, local_files_only=HF_HUB_OFFLINE)
        self.model = AutoModelForImageTextToText.from_pretrained(
            model_id, dtype=dtype, device_map="auto", local_files_only=HF_HUB_OFFLINE
        ).eval()

    def describe(self, image: str = None, video: str = None) -> str:
        """Describe one image or video clip.

        Args:
            image: Path or URL of an image, if provided.
            video: Path or URL of a video, if provided.

        Returns:
            A description of the visible content.
        """

        # Require exactly one visual input.
        if image is None and video is None:
            raise ValueError("Provide an image or video")
        if image is not None and video is not None:
            raise ValueError("Provide only one image or video")
        if self.model is None:
            raise RuntimeError("Visual model has been flushed; create a new VisualDescriber")

        # Prepare the visual input and a concise description prompt.
        start_time = time.perf_counter()
        if video is not None:
            frames, metadata = load_video(str(video), num_frames=self.num_frames, backend="torchcodec")
            media = {"type": "video", "video": frames}
            options = {"video_metadata": metadata, "do_sample_frames": False}
        else:
            media = {"type": "image", "path": str(image)}
            options = {}

        # Ask the model to describe the scene and any readable text.
        messages = [{"role": "user", "content": [
            media,
            {"type": "text", "text": "In 2–4 sentences, describe the visible scenes, objects, people and actions. "
                                     "Include any clearly readable text exactly as shown. "
                                     "Include only details visible in the media; do not guess unclear text."},
        ]}]

        # Prepare tensors on the model's device.
        inputs = self.processor.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True,
            return_dict=True, return_tensors="pt", enable_thinking=False, **options,
        ).to(self.model.device)

        # Generate the description without tracking gradients.
        with torch.inference_mode():
            output = self.model.generate(**inputs, max_new_tokens=256)

        # Decode only the generated tokens as the description.
        generated = output[:, inputs["input_ids"].shape[1]:]
        description = self.processor.batch_decode(generated, skip_special_tokens=True)[0].strip()
        logger.info("Described %s in %.2f seconds", image if image is not None else video,
                    time.perf_counter() - start_time)
        return description

    def describe_chunks(self, chunks: list[dict], show_progress: bool = False) -> list[dict]:
        """Describe video chunks using their source timestamps.

        Args:
            chunks: Chunks containing a video path and start and end times.
            show_progress: Show progress while describing the chunks.

        Returns:
            A list of descriptions with the same timestamps and order as the chunks.
        """
        # Describe each chunk and keep its source time range.
        return [
            {"start": chunk["start"], "end": chunk["end"], "text": self.describe(video=chunk["path"])}
            for chunk in tqdm(chunks, desc="Describing chunks", unit="chunk", disable=not show_progress)
        ]

    def flush(self):
        """Release the model and processor after visual descriptions are complete."""
        # Drop the model references and release unused GPU memory.
        self.model = None
        self.processor = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        logger.info("Released the visual description model")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Choose an image or video to describe.
    parser = argparse.ArgumentParser(description=__doc__)
    media = parser.add_mutually_exclusive_group()
    media.add_argument("--image", help="Image path or URL")
    media.add_argument("--video", help="Video path or URL")
    
    args = parser.parse_args()
    if args.image is None and args.video is None:
        args.video = "chunks/chunk_0000.mp4"

    # Load the model and print the description.
    describer = VisualDescriber()
    print(describer.describe(image=args.image, video=args.video))
