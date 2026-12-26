# Video Search

A desktop app for finding and answering questions about moments in videos. It uses TransNetV2 for scene-based chunking, WeMM-Embedding-2B for embeddings, hybrid search in local Qdrant, and Qwen3.5-4B FP8 for visual descriptions and answers. Whisper Small transcribes speech. The FP8 checkpoint is a community quantization of the official Qwen3.5-4B model.

For the indexing and search flow, see [README.md](README.md).

## Install and run

Install FFmpeg and a compatible NVIDIA CUDA driver. The first model download requires internet access.

```bash
conda create -n video-search python=3.13 ffmpeg -c conda-forge
conda activate video-search

# Install a PyTorch build compatible with your GPU, then the remaining dependencies.
python -m pip install torch==2.10.0 torchvision==0.25.0 torchaudio==2.10.0 --index-url https://download.pytorch.org/whl/cu128
python -m pip install -r requirements.txt

# Allow the model and FP8 kernel to download when needed.
HF_HUB_OFFLINE=0 python -m ui.main
```

Create a collection, add videos, and wait for them to finish preparing. Search with text, images, video, or spoken audio, individually or together. Audio queries are transcribed; non-speech audio is not searched directly.

Settings control the search scope, candidate limit (up to four), maximum answer-video resolution, and overlap when splitting long scenes. Existing WeMM 2B indexes and their earlier visual descriptions are reused, including their recorded chunking settings. New descriptions use Qwen3.5-4B FP8. Existing collections built with WeMM Omni or PE-AV cannot be searched with WeMM 2B: create a new collection and add their videos to build a compatible index. Old files and indexes are not deleted.

## Command line

```bash
# Save scene-based chunks from a video.
python video_chunking.py videos/stockholm_travel.webm --output-dir output/clips

# Index a video and search it, optionally generating an answer.
python search_engine.py --video videos/stockholm_travel.webm --query "a red bus" --answer

# Reuse an existing index.
python search_engine.py --video videos/stockholm_travel.webm --query "a red bus" --skip-index
```

See [eval_data/README.md](eval_data/README.md) for the test queries and the limits of the current evaluation. Generated descriptions, answers, and timestamps can contain errors.
