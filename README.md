# Memento: Search Videos, Find Moments

Inspired by Christopher Nolan's *Memento* (2000), a film that explores memory, fragmented information and the reconstruction of events from scattered pieces of evidence, Memento applies a similar idea to video understanding. We often remember a moment, a conversation, a person or a place, but not exactly where or when we saw it. What if we could search our videos the way we recall memories?

Memento is an AI-powered desktop application that makes video collections searchable through natural language, images, video clips and spoken queries. It retrieves relevant moments, examines their content and generates answers grounded in visual and textual evidence, with references to the original videos and timestamps.

Built with Python and PySide6, Memento runs locally, keeping both your video collection and AI processing on your own machine. It uses TransNetV2 to split videos into scenes, WeMM embeddings and Qdrant for search, Whisper for speech transcription, and Qwen3.5 to examine clips and generate answers.

## Setup

### Dependencies

This Python app uses **FFmpeg** and **TorchCodec** to process video, with **TransNetV2** for scene detection. **PyTorch**, **Transformers** and **Sentence Transformers** run the models, and **kernels** supports FP8 inference.

**Faster-whisper** transcribes speech, and **pysubs2** reads subtitles. **Qdrant** stores the search data locally, and **PySide6** provides the desktop interface. Answer generation needs a compatible NVIDIA GPU; some other stages can run on the CPU.

### Installation

From the project directory on Linux, install the dependencies and start the app:

```bash
# Create and activate the environment.
conda create -n video-search python=3.13 ffmpeg -c conda-forge
conda activate video-search

# Install PyTorch and the project dependencies.
python -m pip install torch==2.10.0 torchvision==0.25.0 torchaudio==2.10.0 --index-url https://download.pytorch.org/whl/cu128
python -m pip install -r requirements.txt

# Start the app with model downloads enabled.
HF_HUB_OFFLINE=0 python -m ui.main
```

**Note:** The PyTorch command uses CUDA 12.8; choose a compatible [PyTorch build](https://pytorch.org/get-started/previous-versions/) for your GPU.

## System Design

![Video search system architecture](docs/architecture.png)

Before a video can be searched, the app breaks it into shorter clips at scene changes. It also transcribes any speech and extracts supported subtitles. Each transcript and subtitle segment has a timestamp, which lets the app attach it to the clips where it occurs.

The app then describes what is visible in each clip and creates embeddings for the clip and its associated text. These are stored in a local Qdrant collection along with the descriptions, transcripts, subtitles and timestamps. Preparing this information ahead of time means the full video does not need to be processed again for every search.

At search time, a user can provide text, an image, a video, spoken audio or a combination. The app prepares the inputs and searches the collection using both meaning and matching words. It combines those results and selects the most relevant clips.

Finally, the answer model examines the selected clips alongside their stored text and the user’s query. When it finds supporting evidence, it returns an answer with the source video and the moment to inspect. If the clips do not support the request, it can report insufficient evidence.

## Video Chunking

**Video chunking** splits a video into shorter clips called chunks. We do this before indexing because models have limits on how much video they can process, and longer inputs require more memory and computation. Searching individual chunks also helps find relevant moments and their timestamps in the original video.

### Methods

We tried fixed-length clips as well as two scene-based approaches: PySceneDetect, which looks for visual changes between frames, and TransNetV2, which uses a neural network to detect shot changes.

The app currently uses **TransNetV2 to split videos into clips**. After detecting the shots, it combines short ones and splits long intervals so the resulting clips stay within a useful size range.

### Settings

| Setting | Default |
|---|---|
| Overlap | 2 seconds (long scenes) |
| Chunk length | 3–30 seconds (scene-based; maximum adjustable) |
| Format | MP4 |
| Resolution | 720p |
| Frame rate | Source FPS |
| Video encoding | H.264, `fast` preset, CRF 23 |
| Audio encoding | AAC |

**Notes:**

- Each chunk includes its start and end time, plus a saved file path or encoded video bytes.
- Choose the maximum clip length and overlap in **Settings → Indexing**. Existing indexed videos are reused.

### Observations

- Scene-based chunking can align clips with visual changes, but detecting those changes adds processing time.
- More chunks require more embeddings and storage.
- Overlap helps preserve context around chunk boundaries, but repeats some content.
- One event can continue across shots, and one shot can sometimes show several events.

## Video Indexing

**Indexing** prepares video chunks so they can be searched without processing the whole video for every query. The app creates embeddings—vectors that represent the content of each chunk—and stores them with their details in a local **Qdrant** collection. These vectors help find similar meanings using **cosine similarity**. Large-scale vector search often uses methods such as [**HNSW**](https://qdrant.tech/documentation/manage-data/indexing/#vector-index) for faster approximate matching. The app also saves each clip as a separate video file for inspection.

### Flow

Each video goes through these steps to prepare its chunks for search:

1. Extract supported subtitles and transcribe speech when available.
2. Split the video into chunks and save the clips.
3. Generate a visual description for each chunk.
4. Create embeddings for the video and available text.
5. Store the embeddings, text and chunk details in Qdrant.

**Note:** WeMM samples video chunks at approximately 2 FPS when creating video embeddings, subject to frame limits.

### Models

The app combines visual and text information: it transcribes available speech, describes each clip, and creates embeddings for the video and text. This gives search several ways to find relevant moments.

We also tested **WeMM-Embedding-Omni-3B** for retrieval before choosing WeMM 2B for the app.

- **Embedding Model:** Creates vectors that represent video and text.
- **Visual Description Model:** Qwen3.5-4B FP8 creates a text description of each chunk's visible content.
- **Speech-to-Text Model:** Whisper transcribes speech from the source video's audio when available.
- **Subtitle Extraction:** FFmpeg extracts supported embedded text subtitles, which `pysubs2` parses.

| Model | Task | Approx. Parameters | Vector Dimensions | Supported Inputs |
|---|---|---:|---:|---|
| [WeMM 2B](https://huggingface.co/tencent/WeMM-Embedding-2B) | Embedding | 3B | 2,048 | Text, Image, Video |
| [Qwen3.5-4B FP8](https://huggingface.co/Hob-forge/Qwen3.5-4B-FP8) | Visual Description And Answers | 4B | — | Text, Image, Video |
| [Whisper Small](https://huggingface.co/openai/whisper-small) | Speech Transcription | 244M | — | Audio |

### Index Types

An index organizes information for search. The app uses two types of searchable data:

- **Vector search:** Uses embeddings of video, descriptions, transcripts and subtitles to find similar content.
- **Text search:** Uses BM25 to find matching words in descriptions, transcripts and subtitles.

### Metadata

Metadata identifies each chunk and helps filter results by video and locate them in the original source. Each indexed chunk includes:

- **Source and clip paths:** Identify the original video and the saved chunk.
- **Timestamps and chunk number:** Locate the chunk in the original video.
- **Chunking settings:** Record the method, length and overlap used.
- **Searchable text:** Includes the visual description and any available transcript and subtitle segments.

### Observations

- Visual and text representations complement each other: video embeddings capture visual content, while descriptions, speech and subtitles provide searchable words.
- Indexing time depends on video length, the number of chunks and the hardware. More chunks also require more storage.
- In one test, indexing a one-minute video with nine chunks took about 1 minute 56 seconds on an RTX 5070 Ti Laptop GPU. Visual descriptions accounted for about 66 seconds.
- Generated descriptions and transcripts can sometimes contain mistakes.

## Video Search

**Video search** finds relevant moments in indexed videos by matching a query against their content. A query can combine text, an image, a video and spoken audio, which is transcribed into text. Search can cover the current video or all ready videos in the current collection, and returns ranked video chunks with their source timestamps.

### Methods

There are different ways to search a collection. Vector search uses embeddings to find content with similar meaning, while text search matches the words in the query against indexed text.

The app currently uses **hybrid search** to bring both together: embeddings can find visual or semantic matches, while BM25 text search helps with specific words and names. **Reciprocal Rank Fusion (RRF)** combines their rankings into one list.

### Flow

Each query goes through these steps to find relevant video chunks:

1. Transcribe spoken audio, describe image or video attachments, and create query embeddings.
2. Compare the query with indexed vectors and text in the selected video or collection.
3. Combine the rankings with RRF and return the top clips and their source timestamps.

**Notes:**

- Video queries use visual content directly. Audio queries are transcribed into text; non-speech sounds are not searched directly.
- Attached query videos are sampled at up to 10 frames for visual description and approximately 2 FPS for WeMM embeddings, subject to frame limits.

### Settings

These settings control where the app searches and how it selects results:

- **Search scope:** Search the current video or collection (default: current collection).
- **Maximum candidates:** Set how many results Fast mode returns and how many clips Deep mode examines, up to 4 (default: 4).
- **Video resolution:** Limit the video input size for answer generation (default: 640 pixels).
- **Deep reranking:** Reorder retrieved clips before answer generation (default: off). Set how many candidates to rerank separately from the final candidate limit.

**Note:** Choose the search scope and candidate limit in **Settings → Search**.

### Observations

- Results depend on the query and the information captured during indexing.
- Audio query attachments are searched through transcribed speech; non-speech sounds in the attachment are not searched directly.

## Answer Generation

**Answer generation** uses the retrieved video chunks to respond to a question. A vision-language model examines the clips alongside their descriptions, transcripts and subtitles when available, then produces an answer with supporting moments and evidence.

### Models

We tested **WeMM-Video 2B** and **Qwen3-VL 2B Instruct FP8** for answering. WeMM-Video is designed to understand video and audio together, while Qwen3-VL Instruct follows multimodal questions and instructions.

We selected [**Qwen3.5-4B FP8**](https://huggingface.co/Hob-forge/Qwen3.5-4B-FP8) for visual description and final answer generation. In our comparison, it produced consistent structured responses and captured some details missed by other models. Thinking mode is optional for answers and is disabled by default.

### Flow

The model processes the search results in these steps:

1. Collect the query and candidate clips from the search results.
2. Pass the query, clips, timestamps and available descriptions, transcripts and subtitles to the model.
3. Examine sampled video frames and generate an answer with supporting evidence.
4. Convert any valid moment offsets into original-video timestamps and return them with the answer.

**Notes:**

- The prompt asks the model to use relevant evidence and report when evidence is insufficient.
- If no clips are found, the app returns an insufficient-evidence response.

### Settings

These settings control the answering model and its video input:

- **Video resolution:** Limit the video frame size during answer generation. Default: 640 pixels.
- **Frame sampling:** Choose 1 or 2 frames per second for Deep mode, up to 128 frames per video (default: 2 FPS).
- **Thinking mode:** Allow the model more time to consider the evidence (default: off).

**Notes:**

- Choose the maximum resolution in **Settings → Search**.
- The number of clips examined depends on the candidate limit.
- The model requires a compatible CUDA GPU.

### Observations

- Answer quality depends on the retrieved clips and available supporting text.
- More clips or larger video frames can increase processing time and GPU memory use.
- Answers, explanations and estimated timestamps can sometimes contain mistakes.

## Evaluation

**Evaluation** checks how well the search pipeline finds relevant moments and how long it takes. We use a set of questions and reviewed video intervals to measure retrieval, and save the generated answers for inspection.

The test set combines manually written and AI-generated questions. The queries and relevance judgments were reviewed manually to improve their quality. It also includes five queries with no matching event in the source videos; for these, the answer should report insufficient evidence when the retrieved clips do not support the request.

### Flow

We use five full videos and 50 queries to test the current pipeline:

1. Prepare the video chunks and index their visual and text information.
2. Run each query through hybrid search and retrieve up to four chunks.
3. Pass the retrieved chunks to the answer model, then save its response along with the search results, timings and any errors.
4. Match the retrieved chunks against the reviewed video intervals and use **ranx** to calculate the retrieval scores.

**Note:**

- The dataset contains travel videos with varied visual scenes and audio, including speech.
- Queries can include text, images, video and spoken audio, on their own or in combination.

### Files

The evaluation data and reports are stored in [eval_data](eval_data/):

- **videos.csv:** Lists the source videos.
- **queries.csv:** Contains the queries, media paths and confirmed no-match flags.
- **qrels.csv:** Contains draft relevance judgments for source-video intervals.
- **assets:** Holds the images, video clips and audio used in queries.
- **review:** Contains evidence and notes for reviewing relevance judgments.
- **results:** Contains the JSON, CSV and readable Markdown reports.

### Example

For query **Q001**, the evaluation records:

- **Query:** “Where is Japan highlighted on a map?”
- **Qrel:** `videos/japan_travel.mp4`, 18.66–26.66 seconds, relevance `1` (clear match).
- **Saved answer:** “Japan is highlighted on a map in Candidate [1] and Candidate [3].”
- **Estimated moment:** Candidate 1 starts at 00:15.37; the model's 0-second offset points to that same time.

**Note:** The qrel identifies a relevant interval. The model's offset estimates when the event occurs within the selected chunk.

### Metrics

The retrieval metrics measure the ranked chunks returned for each query:

- **Hit Rate@1 / @4:** Whether a relevant chunk appears in the first result or the top four.
- **MRR@4:** How high the first relevant chunk appears in the top four.
- **Precision@4:** The proportion of the four result positions occupied by relevant chunks.
- **Recall@4:** The proportion of known relevant chunks found in the top four.
- **nDCG@4:** How well relevant chunks are ranked in the top four, giving clear matches more credit than weak ones.

### Run

With the environment active, run the full evaluation and generate answers:

```bash
python video_evaluation.py --answer --output eval_data/results/new_run.json
```

The script supports these options:

- **`--answer`:** Generate answers for review.
- **`--output`:** Choose a new report path.
- **`--query-limit`:** Limit the number of queries for a quick test.

### Results

The current pipeline completed all 50 queries without search or answer errors. Retrieval scores use the 45 queries with at least one positive judgment.

| Metric | Result |
|---|---:|
| Hit Rate@1 / @4 | 86.7% / 100.0% |
| MRR@4 | 0.922 |
| Precision@4 | 53.3% |
| Recall@4 | 86.8% |
| nDCG@4 | 0.816 |
| Mean search time | 21.86 seconds |
| Mean answer time | 8.93 seconds |
| Mean total time | 30.79 seconds |
| No-match queries with insufficient evidence | 5 / 5 |

## Observations

- AI-generated evaluation questions and relevance judgments need manual review to ensure they accurately reflect the videos.
- Larger video resolutions and more candidate clips can exceed GPU memory. The default maximum video resolution is 640 pixels.
- During experimentation, uniform chunking found the known moment in the top four results for 72.7% of 33 queries. Both TransNetV2 and PySceneDetect reached 84.8%, so we kept TransNetV2.
- The tested WeMM Omni embedding processor rejects an image and video passed together, so all 12 image-plus-video queries returned an error. WeMM 2B completed those queries and was selected for embedding.
- Qwen3.5-4B FP8 was selected for visual description and answer generation. In a comparison with the 2B models, it captured more detail in some answers but was slower.
- Reranking improved Hit@1 from 86.7% to 93.3%, while known-relevant citations were 44/45 without reranking and 43/45 with it. It added 6.04 seconds per query; mean answer time changed from 8.92 to 8.55 seconds, and peak answering memory remained 8.93 GiB.

## Memento Application

Memento brings the search pipeline into a native desktop app built with **Python** and **PySide6**. It keeps your video library, player and search conversation together, so you can find a moment and watch it without leaving the app. Collections and search data are stored locally, and the models run on your machine.

### Search Modes

**Fast mode** returns matching clips with their start times and scores, up to the configured candidate limit. Select a result to open its video at the clip's start.

![Memento Fast mode showing matching video clips](docs/memento-fast-mode.png)

**Deep mode** examines the retrieved clips and generates an answer with references. Each reference shows its video, scene range and, when available, a clickable estimated moment. Thinking mode is optional when a question needs more consideration.

![Memento Deep mode showing an answer and references](docs/memento-deep-mode.png)

### Features

- Organize videos into collections and see when they are ready to search.
- Search the selected video or collection using text, images, video or spoken audio, individually or together.
- Attach media with the **+** button, or record a question with the microphone and edit the transcribed text before sending it.
- Open a result in the built-in player, seek through the video and adjust the volume.
- Adjust clip length and overlap for indexing, the search candidate limit, and video resolution and frame rate for Deep mode. Inspect collection and video properties.

### Flow

1. Create a collection and add videos. Memento prepares and indexes each video before marking it ready.
2. Choose whether to search the selected video or the collection, then select Fast or Deep from **Mode**.
3. Type a question or attach media. To speak a question, click the microphone to record, then click it again to transcribe and review the text.
4. Send the question and open a result or reference to watch the video at the displayed time.

Search settings also control reranking and thinking. Indexing settings apply when a new index is created; existing indexed videos are reused.

The search embedding model loads in the background when the app starts and is reused when possible. It is released when another model needs GPU memory and loaded again when needed.

**Notes:**

- A compatible **NVIDIA GPU with CUDA** is required for answer generation and helps the models process video faster.
- Voice input requires a working microphone; transcription runs locally on the CPU.
- Processing time and memory use depend on the video, the number of clips, frame rate and resolution.
- Search results, generated answers and estimated moments can contain mistakes.

## To Do

- Optimize the workflow to reduce response time and memory usage.
- Add support for video summarization and general visual question answering.
- Explore agentic workflows for multi-step video search and reasoning.

## References

- [ShotBench](https://github.com/NVlabs/ShotBench) — benchmark for video shot boundary detection.
- [PySceneDetect](https://github.com/breakthrough/pyscenedetect) — video scene detection library.
- [TransNetV2](https://github.com/soCzech/TransNetV2) — neural network for shot boundary detection.
- [PyAV](https://github.com/PyAV-Org/PyAV) — Python bindings for FFmpeg libraries.
- [FrameSelect](https://github.com/amazon-science/FrameSelect) — library for video frame selection and evaluation.
- [WeMM-Embedding-Omni-3B](https://huggingface.co/tencent/WeMM-Embedding-Omni-3B) — multimodal embedding model.
- [WeMM-Video-2B](https://huggingface.co/tencent/WeMM-Video-2B) — video understanding model.
- [OmniEVIE-4B](https://huggingface.co/tencent/OmniEVIE-4B) — multimodal video understanding model.
- [TimeLens2-8B](https://huggingface.co/MCG-NJU/TimeLens2-8B) — video understanding model.
- [ViDoRe V3](https://paperswithcode.co/benchmark/vidore-v3) — visual document retrieval benchmark.
- [PE-AV Large](https://huggingface.co/facebook/pe-av-large) — audio and video embedding model.
- [NVIDIA: Multimodal RAG for Video and Audio](https://developer.nvidia.com/blog/an-easy-introduction-to-multimodal-retrieval-augmented-generation-for-video-and-audio/) — introduction to multimodal retrieval.
- [NVIDIA: Searchable Video with AI Agents and Skills](https://developer.nvidia.com/blog/transform-video-into-instantly-searchable-actionable-intelligence-with-ai-agents-and-skills) — using AI agents to search video.
