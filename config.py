"""Shared settings for video search."""

import os
from pathlib import Path

# Use cached Hugging Face files unless online access is explicitly enabled.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
HF_HUB_OFFLINE = os.environ["HF_HUB_OFFLINE"].strip().upper() in {"1", "ON", "YES", "TRUE"}

# Prefer the locally converted checkpoint; otherwise use its matching Hub release.
_local_vision_model = Path(__file__).resolve().parent / "models/qwen35_4b_fp8"
QWEN_VISION_MODEL = (str(_local_vision_model) if (_local_vision_model / "config.json").is_file()
                     else "Hob-forge/Qwen3.5-4B-FP8")

# Embedding model, vector size, and local search collection.
EMBEDDING_MODELS = {
    "2b": ("wemm_chunks_v2", 2048, "tencent/WeMM-Embedding-2B"),
}
EMBEDDING_MODEL_LABELS = {"2b": "WeMM 2B", "omni": "WeMM Omni 3B", "peav": "PE-AV Large"}

VIDEOS_DIR = "videos"
DEFAULT_VIDEO = f"{VIDEOS_DIR}/stockholm_travel.webm"
CHUNKS_DIR = "chunks"
CHUNK_HEIGHT = 720
CHUNK_FPS = None  # Keep the source frame rate unless an FPS is specified.
CHUNK_FORMAT = "mp4"
CHUNK_PRESET = "fast"
CHUNK_CRF = 23
SCENE_MIN_DURATION = 3
SCENE_MAX_DURATION = 30

# Prompt instructions and metadata for a single multi-clip answering call.
VIDEO_CANDIDATE_PROMPT = (
    "Candidate [{number}]:\n"
    "Source video: {source_video}\n"
    "Original-video time range: {source_time}\n"
    "Search ranking score: {search_score}\n"
    "The candidate video immediately follows this text. The following descriptions, "
    "transcripts and subtitles may contain mistakes:\n"
    "Visual description: {description}\n"
    "Transcript: {transcript}\n"
    "Subtitles: {subtitles}"
)

VIDEO_FINAL_PROMPT = '''Question or search request:
{question}

You will receive one or more candidate video clips. Each clip has a
label such as Candidate [1] or Candidate [2], immediately followed
by its video.

Candidate IDs:
- A candidate ID identifies one complete video clip.
- Every frame from that clip belongs to the same candidate ID.
- Frame numbers and timestamps are not candidate IDs.
- Use only the IDs shown in the supplied candidate labels.

Evidence:
- Examine the candidate videos and any supplied descriptions,
  transcripts, subtitles, or query media.
- Descriptions, transcripts, and subtitles may contain mistakes.
- Search ranking scores indicate relative retrieval ranking, not proof that
  a clip matches. Consider them alongside the content, not as evidence.
- Base your answer only on relevant evidence.
- A short phrase is a request to find matching content. If a candidate
  supports the request, report the match and cite it, even if other clips
  do not match.
- Report insufficient evidence only when none of the candidates supports
  the requested content. Do not invent details to make a match.

For each candidate that supports the answer:
- Copy the number from its Candidate [N] label into source_id.
- Explain what is visible or otherwise supports the answer.
- Set moment_offset_seconds to when the requested event or supporting
  evidence appears, measured in elapsed seconds from the start of that
  candidate clip, not from the start of the original video.
- Return the offset as a JSON number, not an MM:SS or HH:MM:SS string.
  The app adds the clip's start time to calculate the original-video time.
- Use null for moment_offset_seconds if the sampled frames do not
  support a reasonable estimate. Do not invent a precise time.

For first or last questions, limit the answer to the retrieved
evidence. It may not cover the whole source video.

Return exactly one JSON object without markdown. Do not put candidate
IDs in the answer text; put them only in evidence.source_id.
Do not write original-video timestamps or ranges in the answer.

Reference output for an event supported by Candidate [1]:
{{
  "status": "found",
  "answer": "The bird appears around 5 seconds into the clip.",
  "evidence": [
    {{
      "source_id": 1,
      "explanation": "A bird is visible flying above the city.",
      "moment_offset_seconds": 5
    }}
  ]
}}

The reference is only an example. Choose source_id and the offset
from the supplied evidence, not from the example.

After examining all candidates, if none supports the requested content, return:
{{
  "status": "insufficient_evidence",
  "answer": "The supplied clips do not show the event.",
  "evidence": []
}}'''
