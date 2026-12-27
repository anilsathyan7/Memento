"""Answer questions about retrieved video clips with Qwen3.5-4B FP8."""

from abc import ABC, abstractmethod
import argparse
import gc
import json
import logging
import math
from numbers import Real
import re
import time

from config import HF_HUB_OFFLINE, QWEN_VISION_MODEL, VIDEO_CANDIDATE_PROMPT, VIDEO_FINAL_PROMPT

import torch
from transformers import AutoConfig, AutoModelForImageTextToText, AutoProcessor, LogitsProcessor, LogitsProcessorList

logger = logging.getLogger(__name__)


class PresencePenalty(LogitsProcessor):
    """Penalize tokens already generated without penalizing the prompt."""

    def __init__(self, prompt_length: int, penalty: float):
        self.prompt_length = prompt_length
        self.penalty = penalty

    def __call__(self, input_ids, scores):
        generated = input_ids[:, self.prompt_length:]
        if generated.shape[1]:
            present = torch.zeros_like(scores, dtype=torch.bool)
            present.scatter_(1, generated, True)
            scores = scores - present.to(scores.dtype) * self.penalty
        return scores


def _video_metadata(path):
    """Read dimensions and timing without decoding or modifying the video.

    Args:
        path: Path to the video.

    Returns:
        A tuple of width, height, frame count, and frame rate.
    """
    import av

    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        return stream.width, stream.height, stream.frames, float(stream.average_rate or 0)


def _frame_pixel_limit(width, height, max_resolution):
    """Convert a longest-side limit to a per-frame area.

    Args:
        width: Video width in pixels.
        height: Video height in pixels.
        max_resolution: Maximum length of the longest side in pixels.

    Returns:
        A pixel-area limit preserving the video's aspect ratio.
    """
    if width <= 0 or height <= 0:
        raise ValueError("Video dimensions are unavailable")
    longest = max_resolution // 32 * 32
    pixels = int(longest * longest * min(width, height) / max(width, height))
    if pixels < 4096:
        raise ValueError("Video aspect ratio is too wide for the selected resolution")
    return pixels


def source_time_range(candidate: dict) -> str:
    """Format a candidate's original-video time range.

    Args:
        candidate: Clip metadata containing start and end times in seconds.

    Returns:
        The formatted time range, or "unavailable" if the times are invalid.
    """
    # Require a finite, ordered range before formatting it.
    start, end = candidate.get("start"), candidate.get("end")
    if any(isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value)
           for value in (start, end)) or start < 0 or end <= start:
        return "unavailable"

    def timestamp(seconds):
        """Format a time in seconds as hours, minutes, seconds, and milliseconds.

        Args:
            seconds: Time in seconds.

        Returns:
            A timestamp in HH:MM:SS.mmm format.
        """
        whole_seconds, milliseconds = divmod(round(seconds * 1000), 1000)
        minutes, seconds = divmod(whole_seconds, 60)
        hours, minutes = divmod(minutes, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{milliseconds:03d}"

    return f"{timestamp(start)} to {timestamp(end)} ({start:.3f} to {end:.3f} seconds)"


def _timestamps_conflict(text: str, evidence: list[dict]) -> bool:
    """Detect timestamps outside every cited clip range.

    Args:
        text: Answer and evidence text to check for HH:MM:SS timestamps.
        evidence: Evidence entries with start and end times in seconds.

    Returns:
        True if a recognized timestamp falls outside all valid cited ranges.
    """
    # Compare recognized timestamps against all available evidence ranges.
    matches = re.findall(r"(?<!\d)(\d{1,3}):([0-5]\d):([0-5]\d(?:\.\d+)?)(?!\d)", text)
    ranges = [(item["start"], item["end"]) for item in evidence if item["start"] is not None]
    if not matches or not ranges:
        return False
    for hours, minutes, seconds in matches:
        value = int(hours) * 3600 + int(minutes) * 60 + float(seconds)
        if not any(start - 0.001 <= value <= end + 0.001 for start, end in ranges):
            return True
    return False


def parse_structured_answer(response: str, sources: list[dict]) -> dict:
    """Parse an answer and attach source ranges and optional moment estimates.

    Args:
        response: Model-generated JSON, optionally wrapped in a code fence.
        sources: Candidate metadata in the order used for source IDs.

    Returns:
        A dictionary containing the status, answer, evidence, and sources.
        Each evidence item has an ``estimated_time`` in original-video seconds,
        or ``None`` if the model does not give a valid within-clip estimate.
        The estimate is not verified to match the event. Invalid output is
        returned as an unstructured answer; timestamps outside the cited clip
        ranges are marked as inconsistent.
    """
    # 1. Remove an optional JSON code fence while preserving the original text.
    original_response = response.strip()
    raw = original_response
    if raw.startswith("```") and raw.endswith("```"):
        lines = raw.splitlines()
        if len(lines) >= 3 and lines[0].strip() in ("```", "```json") and lines[-1].strip() == "```":
            raw = "\n".join(lines[1:-1])

    try:
        # 2. Parse JSON and validate the required answer fields.
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get("status") not in ("found", "insufficient_evidence"):
            raise ValueError("invalid response status")
        if not isinstance(data.get("answer"), str) or not data["answer"].strip():
            raise ValueError("missing answer")
        if not isinstance(data.get("evidence"), list):
            raise ValueError("evidence must be a list")
        
        # 3. Validate evidence and attach times from the matching sources.
        evidence = []
        seen = set()
        for item in data["evidence"]:
            if not isinstance(item, dict):
                raise ValueError("invalid evidence item")
            source_id = item.get("source_id")
            explanation = item.get("explanation")
            if (isinstance(source_id, bool) or not isinstance(source_id, int)
                    or source_id < 1 or source_id > len(sources) or source_id in seen):
                raise ValueError("invalid or duplicate source ID")
            if not isinstance(explanation, str) or not explanation.strip():
                raise ValueError("missing evidence explanation")
            source = sources[source_id - 1]
            valid_time = source_time_range(source) != "unavailable"
            offset = item.get("moment_offset_seconds")
            estimate = None
            if (valid_time and isinstance(offset, Real) and not isinstance(offset, bool)
                    and math.isfinite(offset) and 0 <= offset < source["end"] - source["start"]):
                absolute = source["start"] + float(offset)
                if source["start"] <= absolute < source["end"]:
                    estimate = absolute
            if offset is not None and estimate is None:
                logger.warning("Ignored invalid moment offset for source %s", source_id)
            evidence.append({"source_id": source_id, "explanation": explanation.strip(),
                             "start": source.get("start") if valid_time else None,
                             "end": source.get("end") if valid_time else None,
                             "estimated_time": estimate})
            seen.add(source_id)
        if data["status"] == "found" and not evidence:
            raise ValueError("found answer has no evidence")

        # 4. Check that numbered citations are included in the evidence.
        cited_ids = {int(number) for group in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", data["answer"])
                     for number in group.split(",")}
        if not cited_ids.issubset(seen):
            raise ValueError("answer cites a source not present in evidence")
        
        # 5. Flag recognized timestamps outside all cited clip ranges.
        text = "\n".join([data["answer"], *(item["explanation"] for item in evidence)])
        status = data["status"]
        if _timestamps_conflict(text, evidence):
            status = "inconsistent_timestamps"
            logger.warning("Model response contains a timestamp outside the cited clip ranges")
        return {"status": status, "answer": data["answer"].strip(), "evidence": evidence,
                "sources": sources}
    except (ValueError, TypeError):
        # Preserve the model response when it cannot be validated.
        logger.warning("Answering model returned invalid structured output; returning its response as text")
        return {"status": "unstructured", "answer": original_response, "evidence": [], "sources": sources}


class BaseVideoAnswerer(ABC):
    """Shared candidate handling for video answering models."""

    def __init__(self, max_frames: int = 128, max_video_resolution: int = None, video_fps: float = 2.0):
        """Initialize the settings shared by video answerers.

        Args:
            max_frames: Maximum number of sampled frames per video.
            max_video_resolution: Optional maximum length of a video's longest side in pixels.
            video_fps: Frame sampling rate for video input.

        Raises:
            ValueError: If max_frames is not positive.
            RuntimeError: If CUDA is unavailable.
        """
        # Validate the frame limit and check that CUDA is available.
        if max_frames <= 0:
            raise ValueError("Maximum video frames must be positive")
        if max_video_resolution is not None and (
                isinstance(max_video_resolution, bool) or not isinstance(max_video_resolution, int)
                or max_video_resolution < 64):
            raise ValueError("Maximum video resolution must be at least 64 pixels")
        if not torch.cuda.is_available():
            raise RuntimeError("Video answering requires a compatible CUDA GPU")
        self.max_frames = max_frames
        self.max_video_resolution = max_video_resolution
        self.video_fps = video_fps

    def _build_content(self, text: str, image: str = None, video: str = None,
                       candidate_video: str = None, *, candidates: list[dict] = None) -> list[dict]:
        """Build the labelled query and candidate media shared by both answerers.

        Args:
            text: Prompt text to include with the media.
            image: Optional query image path or URL.
            video: Optional query video path or URL.
            candidate_video: Optional single candidate video path.
            candidates: Optional candidate metadata with video paths and context.

        Returns:
            A list of content items for the model's chat template.

        Raises:
            RuntimeError: If the model has been flushed.
            ValueError: If the prompt or candidate inputs are invalid.
        """
        # Check that the model is loaded and the prompt is not empty.
        if self.model is None:
            raise RuntimeError("Answering model has been flushed; create a new answerer")
        if not text or not text.strip():
            raise ValueError("Provide a text prompt")
        if candidate_video is not None and candidates is not None:
            raise ValueError("Provide candidate_video or candidates, not both")

        # Label query media separately from the candidate clips.
        content = []
        if image is not None:
            content.append({"type": "text", "text": "Query image:"})
            content.append({"type": "image", "image": str(image)})
        if video is not None:
            content.append({"type": "text", "text": "Query video:"})
            content.append({"type": "video", "video": str(video), "fps": self.video_fps, "max_frames": self.max_frames})
        content.append({"type": "text", "text": text})
        if candidate_video is not None:
            content.append({"type": "video", "video": str(candidate_video), "fps": self.video_fps,
                            "max_frames": self.max_frames})

        # Add each numbered candidate clip with its timestamps and supporting text.
        for number, candidate in enumerate(candidates or [], 1):
            if not candidate.get("chunk_path"):
                raise ValueError(f"Candidate {number} has no chunk_path")
            content.append({"type": "text", "text": VIDEO_CANDIDATE_PROMPT.format(
                number=number, source_video=candidate.get("video_id") or candidate.get("video_path") or "unknown",
                source_time=source_time_range(candidate), description=candidate.get("description") or "",
                transcript=candidate.get("transcript") or "", subtitles=candidate.get("subtitles") or "",
                search_score=candidate.get("score") if candidate.get("score") is not None else "unavailable",
            )})
            content.append({"type": "video", "video": str(candidate["chunk_path"]), "fps": self.video_fps,
                            "max_frames": self.max_frames})

        return content

    @abstractmethod
    def generate(self, text: str, image: str = None, video: str = None,
                 candidate_video: str = None, *, candidates: list[dict] = None) -> str:
        """Generate a response using the model's own processor.

        Args:
            text: Prompt to answer.
            image: Optional query image path or URL.
            video: Optional query video path or URL.
            candidate_video: Optional single candidate video path.
            candidates: Optional candidate metadata with video paths and context.

        Returns:
            The model's generated response as text.
        """

    def answer(self, candidates: list[dict], query: str = None, *,
               image: str = None, video: str = None) -> dict:
        """Answer a query using retrieved video clips and their stored text.

        Args:
            candidates: Search results with chunk paths, timestamps, and text.
            query: Optional natural-language question or search query.
            image: Optional query image path or URL.
            video: Optional query video path or URL.

        Returns:
            An answer and numbered candidate sources with their timestamps.

        Raises:
            ValueError: If the query or candidate metadata is invalid.
        """

        # Validate all candidates before sending them to the model.
        if not (query and query.strip()) and image is None and video is None:
            raise ValueError("Provide a text, image, or video query")
        if not candidates:
            return {"status": "insufficient_evidence", "answer": "No relevant video clips were found.",
                    "evidence": [], "sources": []}

        sources = []
        question = query or "Find content matching the query media."
        for number, candidate in enumerate(candidates, 1):
            if not candidate.get("chunk_path"):
                raise ValueError(f"Candidate {number} has no chunk_path")

            sources.append({**candidate, "source_id": number})

        # Compare the clips and their original-video time ranges in one call.
        logger.info("Examining %d candidates in one answering call", len(candidates))
        prompt = VIDEO_FINAL_PROMPT.format(question=question)
        response = self.generate(prompt, image=image, video=video, candidates=candidates)
        return parse_structured_answer(response, sources)

    def flush(self):
        """Release the model and processor after answering."""
        # Drop model references and release unused GPU memory.
        self.model = None
        self.processor = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        logger.info("Released the answering model")


class QwenVideoAnswerer(BaseVideoAnswerer):
    """Answer from video frames with Qwen3.5-4B FP8."""

    def __init__(self, model_id: str = QWEN_VISION_MODEL, max_frames: int = 128,
                 max_video_resolution: int = None, thinking: bool = False, video_fps: float = 2.0):
        """Load the FP8 checkpoint and processor on CUDA.

        Args:
            model_id: Hugging Face model identifier or local model path.
            max_frames: Maximum number of sampled frames per video.
            max_video_resolution: Optional maximum length of a video's longest side in pixels.
            thinking: Whether to enable the model's thinking mode.
            video_fps: Frame sampling rate for video input.

        Raises:
            ValueError: If max_frames is not positive.
            RuntimeError: If CUDA is unavailable.
        """

        super().__init__(max_frames, max_video_resolution, video_fps)
        self.thinking = thinking

        # Load the processor and preserve the checkpoint's BF16 layers.
        self.processor = AutoProcessor.from_pretrained(model_id, local_files_only=HF_HUB_OFFLINE)
        self.processor.video_processor.max_frames = max_frames
        model_config = AutoConfig.from_pretrained(model_id, local_files_only=HF_HUB_OFFLINE)
        quantization = getattr(model_config, "quantization_config", None)

        # Map the checkpoint's BF16 exclusions to the Transformers setting.
        if isinstance(quantization, dict) and not quantization.get("modules_to_not_convert"):
            quantization["modules_to_not_convert"] = quantization.get("ignored_layers", [])

        # Load the configured model on the GPU.
        self.model = AutoModelForImageTextToText.from_pretrained(
            model_id, config=model_config, dtype=torch.bfloat16, device_map="cuda:0",
            local_files_only=HF_HUB_OFFLINE,
        ).eval()
        logger.info("Loaded answering model %s in FP8 on CUDA", model_id)

    def generate(self, text: str, image: str = None, video: str = None,
                 candidate_video: str = None, *, candidates: list[dict] = None) -> str:
        """Generate a Qwen response using timestamped video frames.

        Args:
            text: Prompt to answer.
            image: Optional query image path or URL.
            video: Optional query video path or URL.
            candidate_video: Optional single candidate video path.
            candidates: Optional candidate metadata with video paths and context.

        Returns:
            The model's generated response as text.
        """

        start_time = time.perf_counter()

        # Tokenize the prompt and sample video frames for the GPU.
        content = self._build_content(text, image=image, video=video,
                                      candidate_video=candidate_video, candidates=candidates)
        total_pixels = 20 * 768 * 32 * 32
        if getattr(self, "max_video_resolution", None):
            # Qwen uses one total pixel budget for every video in the request.
            for item in content:
                if item["type"] != "video":
                    continue
                width, height, frames, fps = _video_metadata(item["video"])
                if frames <= 0 or fps <= 0:
                    raise ValueError("Video frame count or frame rate is unavailable")
                sampled = min(max(int(frames / fps * self.video_fps), self.processor.video_processor.min_frames),
                              self.max_frames, frames)
                pixels = _frame_pixel_limit(width, height, self.max_video_resolution)
                total_pixels = min(total_pixels, sampled * pixels)
        inputs = self.processor.apply_chat_template(
            [{"role": "user", "content": content}], tokenize=True, add_generation_prompt=True,
            return_dict=True, return_tensors="pt", enable_thinking=getattr(self, "thinking", False),
            processor_kwargs={"videos_kwargs": {
                "fps": self.video_fps, "do_sample_frames": True,
                # Qwen treats these as a total pixel budget across video frames.
                "size": {"shortest_edge": 4096, "longest_edge": total_pixels},
            }},
        ).to("cuda:0")

        # Use Qwen's recommended sampling for general tasks in each mode.
        thinking = getattr(self, "thinking", False)
        sampling = {"temperature": 1.0 if thinking else 0.7,
                    "top_p": 0.95 if thinking else 0.8, "top_k": 20}
        processors = LogitsProcessorList([PresencePenalty(inputs["input_ids"].shape[1], 1.5)])
        with torch.inference_mode():
            output = self.model.generate(**inputs, max_new_tokens=8192, do_sample=True,
                                         logits_processor=processors, **sampling)
        generated = output[0, inputs["input_ids"].shape[1]:]
        if getattr(self, "thinking", False):
            # Discard thinking tokens and expose only the final response.
            tokens = generated.tolist()
            marker = self.processor.tokenizer.encode("</think>", add_special_tokens=False)
            end = next((i + len(marker) for i in range(len(tokens) - len(marker) + 1)
                        if tokens[i:i + len(marker)] == marker), None)
            if not marker or end is None:
                raise RuntimeError("The answer model did not finish thinking within the output limit.")
            generated = generated[end:]
        answer = self.processor.tokenizer.decode(generated, skip_special_tokens=True).strip()

        logger.info("Generated response in %.2f seconds", time.perf_counter() - start_time)
        return answer


VideoAnswerer = QwenVideoAnswerer


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", required=True, help="Question or instruction")
    parser.add_argument("--candidate-video", help="Video to examine")
    parser.add_argument("--image", help="Optional query image")
    parser.add_argument("--video", help="Optional query video")
    parser.add_argument("--max-video-resolution", type=int, help="Maximum video side length")
    args = parser.parse_args()
    answerer = QwenVideoAnswerer(max_video_resolution=args.max_video_resolution)
    try:
        print(answerer.generate(args.query, image=args.image, video=args.video,
                                candidate_video=args.candidate_video))
    finally:
        answerer.flush()
