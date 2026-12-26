"""Generate text, image, and video embeddings with WeMM."""

from abc import ABC, abstractmethod
import argparse
import gc
import logging

from config import HF_HUB_OFFLINE

import torch
from qwen_vl_utils import process_vision_info
from transformers import AutoModel, AutoProcessor

logger = logging.getLogger(__name__)


class BaseEmbedder(ABC):
    """Define the shared embedding interface and release model resources."""

    @abstractmethod
    def encode(self, text: str = None, video: str = None):
        """Generate an embedding for the supplied input."""

    def flush(self):
        """Release the model and processor after embedding is complete."""
        self.model = None
        self.processor = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        logger.info("Released the embedding model")


class WeMMEmbedder(BaseEmbedder):
    """Load WeMM once and encode one or more input modalities together."""

    def __init__(self, model_id: str = "tencent/WeMM-Embedding-2B"):
        """Load the model and its processor.

        Args:
            model_id: Hugging Face model identifier or local model path.
        """
        dtype = torch.bfloat16 if torch.cuda.is_available() else torch.float32
        self.processor = AutoProcessor.from_pretrained(
            model_id, trust_remote_code=True, local_files_only=HF_HUB_OFFLINE
        )
        self.model = AutoModel.from_pretrained(
            model_id, trust_remote_code=True, dtype=dtype, device_map="auto", local_files_only=HF_HUB_OFFLINE
        ).eval()

    def encode(self, text: str = None, image: str = None, video: str = None):
        """Generate an embedding for text, an image, a video, or a combination.

        Args:
            text: Text to encode, if provided.
            image: Path or URL of an image, if provided.
            video: Path or URL of a video, if provided.

        Returns:
            A tensor containing one embedding for the supplied input.
        """

        # Collect the supplied modalities into one input.
        content = []
        if image is not None:
            content.append({"type": "image", "image": image})
        if video is not None:
            content.append({"type": "video", "video": video})
        if text is not None:
            content.append({"type": "text", "text": text})
        if not content:
            raise ValueError("Provide text, image, or video")
        if self.model is None:
            raise RuntimeError("Embedding model has been flushed; create a new WeMMEmbedder")

        # Format the input with the model's chat template.
        messages = [{"role": "user", "content": content}]
        prompt = self.processor.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=False
        )

        # Prepare images and videos for the processor.
        images, videos, video_kwargs = process_vision_info(
            messages, image_patch_size=16,
            return_video_kwargs=True, return_video_metadata=True,
        )

        # Separate video frames from their metadata.
        if videos is not None:
            videos, video_metadata = zip(*videos)
            videos, video_metadata = list(videos), list(video_metadata)
        else:
            video_metadata = None

        # Convert the inputs to tensors on the model's device.
        inputs = self.processor(
            text=prompt, images=images, videos=videos,
            video_metadata=video_metadata, return_tensors="pt", **video_kwargs,
        ).to(self.model.device)

        # Generate the embedding without tracking gradients.
        with torch.inference_mode():
            return self.model.embedding(**inputs)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text", help="Text to embed")
    parser.add_argument("--image", help="Image path or URL")
    parser.add_argument("--video", help="Video path or URL")
    args = parser.parse_args()
    embedder = WeMMEmbedder()
    try:
        print(embedder.encode(text=args.text, image=args.image, video=args.video))
    finally:
        embedder.flush()
