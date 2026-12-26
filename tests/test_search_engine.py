import hashlib
import importlib.util
import io
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4


class FakeTensor:
    def __init__(self, position):
        self.position = position

    def detach(self):
        return self

    def float(self):
        return self

    def cpu(self):
        return self

    def reshape(self, *_args):
        return self

    def tolist(self):
        return [1.0 if i == self.position else 0.0 for i in range(2048)]


@unittest.skipUnless(
    all(importlib.util.find_spec(name) for name in ("qdrant_client", "torch", "faster_whisper", "transformers", "qwen_vl_utils")),
    "Qdrant and model dependencies are not installed",
)
class WeMMSearchTests(unittest.TestCase):



    def test_main_skip_index_searches_existing_video(self):
        from qdrant_client import QdrantClient, models

        script = str(Path(__file__).resolve().parents[1] / "search_engine.py")
        for indexed in (True, False):
            with self.subTest(indexed=indexed), tempfile.TemporaryDirectory() as temp:
                client = QdrantClient(path=str(Path(temp) / "db"))
                client.create_collection("wemm_chunks_v2", vectors_config={
                    name: models.VectorParams(size=2048, distance=models.Distance.COSINE)
                    for name in ("video", "description_vector", "transcript_vector", "subtitles_vector")
                })
                if indexed:
                    client.upsert("wemm_chunks_v2", points=[
                        models.PointStruct(id=1, vector={"video": FakeTensor(0).tolist()},
                                           payload={"video_id": "chosen", "description": "a boat"}),
                        models.PointStruct(id=2, vector={"video": FakeTensor(0).tolist()},
                                           payload={"video_id": "other", "description": "a boat"}),
                    ])
                with patch("qdrant_client.QdrantClient", return_value=client), \
                     patch("multimodal_embedding.WeMMEmbedder") as embedder_cls, \
                     patch("speech_transcription.Transcriber"), \
                     patch("visual_description.VisualDescriber") as describer_cls, \
                     patch("video_utils.load_video", return_value={"video_id": "chosen"}) as load, \
                     patch("video_chunking.chunk_video") as split, \
                     patch.object(sys, "argv", [script, "--skip-index", "--video", "chosen.mp4", "--query", "boat"]), \
                     patch("sys.stdout", new_callable=io.StringIO) as output, \
                     patch("sys.stderr", new_callable=io.StringIO) as errors:
                    embedder_cls.return_value.encode.return_value = FakeTensor(0)
                    if indexed:
                        runpy.run_path(script, run_name="__main__")
                        self.assertEqual([result["video_id"] for result in json.loads(output.getvalue())], ["chosen"])
                    else:
                        with self.assertRaises(SystemExit) as error:
                            runpy.run_path(script, run_name="__main__")
                        self.assertEqual(error.exception.code, 2)
                        self.assertIn("no indexed chunks found", errors.getvalue())
                        embedder_cls.assert_not_called()
                    load.assert_called_once_with("chosen.mp4", include_video_id=True)
                    split.assert_not_called()
                    describer_cls.assert_not_called()



    def test_main_indexes_and_searches_default_video(self):
        from qdrant_client import QdrantClient

        script = str(Path(__file__).resolve().parents[1] / "search_engine.py")
        with tempfile.TemporaryDirectory() as temp:
            client = QdrantClient(path=str(Path(temp) / "db"))
            with patch("qdrant_client.QdrantClient", return_value=client), \
                 patch("multimodal_embedding.WeMMEmbedder") as embedder_cls, \
                 patch("speech_transcription.Transcriber"), \
                 patch("visual_description.VisualDescriber") as describer_cls, \
                 patch("video_utils.load_video", return_value={
                     "path": Path("/video.webm"), "video_id": "video-id", "streams": [],
                 }) as load, \
                 patch("video_chunking.chunk_video", return_value=[{"path": "clip.mp4", "start": 0, "end": 10}]), \
                 patch.object(sys, "argv", [script]), \
                 patch("sys.stdout", new_callable=io.StringIO) as output:
                embedder_cls.return_value.encode.return_value = FakeTensor(0)
                describer_cls.return_value.describe_chunks.return_value = [
                    {"start": 0, "end": 10, "text": "an animal on the ground"},
                ]
                runpy.run_path(script, run_name="__main__")
                load.assert_called_once_with("videos/stockholm_travel.webm", include_video_id=True)
                embedder_cls.return_value.encode.assert_any_call(text="an animal on the ground")
                self.assertEqual(json.loads(output.getvalue())[0]["video_id"], "video-id")

    def test_previous_collection_is_preserved(self):
        from qdrant_client import QdrantClient, models
        from search_engine import WeMMSearch

        with tempfile.TemporaryDirectory() as temp:
            db_path = str(Path(temp) / "db")
            client = QdrantClient(path=db_path)
            client.create_collection("wemm_chunks", vectors_config={
                "video": models.VectorParams(size=2048, distance=models.Distance.COSINE),
            })
            client.upsert("wemm_chunks", points=[models.PointStruct(
                id=1, vector={"video": FakeTensor(0).tolist()}, payload={"source": "old"},
            )])
            client.close()
            with patch("search_engine.WeMMEmbedder"), patch("search_engine.Transcriber"), \
                 patch("search_engine.VisualDescriber"):
                engine = WeMMSearch(db_path=db_path)
                try:
                    self.assertEqual(engine.collection, "wemm_chunks_v2")
                    self.assertEqual(engine.client.count("wemm_chunks").count, 1)
                    self.assertEqual(engine.client.count(engine.collection).count, 0)
                finally:
                    engine.close()
                engine = WeMMSearch(db_path=db_path, recreate_collection=True)
                try:
                    self.assertEqual(engine.client.count("wemm_chunks").count, 1)
                finally:
                    engine.close()

    def test_hybrid_uses_stored_text_vectors(self):
        from qdrant_client import models
        from search_engine import WeMMSearch

        with tempfile.TemporaryDirectory() as temp, \
             patch("search_engine.WeMMEmbedder") as embedder_cls, \
             patch("search_engine.Transcriber"), patch("search_engine.VisualDescriber"):
            embedder_cls.return_value.encode.return_value = FakeTensor(0)
            engine = WeMMSearch(db_path=str(Path(temp) / "db"))
            try:
                engine.client.upsert(engine.collection, points=[
                    models.PointStruct(id=1, vector={"video": FakeTensor(0).tolist()},
                                       payload={"video_id": "one", "description": "unrelated"}),
                    models.PointStruct(id=2, vector={"video": FakeTensor(0).tolist(),
                                                    "description_vector": FakeTensor(0).tolist()},
                                       payload={"video_id": "two", "description": "a vessel leaves harbor"}),
                ])
                self.assertEqual(engine.search("embarking", limit=1)[0]["video_id"], "two")
                self.assertEqual(engine.search("embarking", limit=1, video_id="one")[0]["video_id"], "one")
            finally:
                engine.close()


    def test_index_subtitles_and_audio(self):
        from search_engine import WeMMSearch

        with tempfile.TemporaryDirectory() as temp, \
             patch("search_engine.WeMMEmbedder") as embedder_cls, \
             patch("search_engine.Transcriber") as transcriber_cls, \
             patch("search_engine.SubtitleExtractor") as subtitle_cls, \
             patch("search_engine.VisualDescriber") as describer_cls, \
             patch("search_engine.load_video", return_value={
                 "path": Path("/video.mp4"), "video_id": "video-id",
                 "streams": [{"codec_type": "audio"}, {"codec_type": "subtitle"}],
             }), \
             patch("search_engine.chunk_video", return_value=[{"path": "clip.mp4", "start": 0, "end": 10}]):
            embedder_cls.return_value.encode.return_value = FakeTensor(0)
            describer_cls.return_value.describe.return_value = "a red boat"
            describer_cls.return_value.describe_chunks.side_effect = lambda chunks, **kwargs: [
                {"start": chunk["start"], "end": chunk["end"], "text": "a red boat"} for chunk in chunks
            ]
            subtitle_cls.return_value.extract.return_value = [{"start": 1, "end": 2, "text": "subtitle words"}]
            transcriber_cls.return_value.transcribe.return_value = [{"start": 1, "end": 2, "text": "spoken words"}]
            engine = WeMMSearch(db_path=str(Path(temp) / "db"))
            try:
                with self.assertLogs("search_engine", level="INFO") as logs:
                    engine.index(["video.mp4"])
                    result = engine.search("subtitle")[0]
                self.assertTrue(any("Indexed 1 chunks" in message and "seconds" in message for message in logs.output))
                self.assertTrue(any("Search returned 1 results" in message and "seconds" in message for message in logs.output))
                self.assertEqual(result["subtitles"], "subtitle words")
                self.assertEqual(result["transcript"], "spoken words")
                self.assertEqual(result["subtitle_segments"][0]["start"], 1)
                self.assertEqual(result["transcript_source"], "audio")
                self.assertEqual(result["description"], "a red boat")
                points, _ = engine.client.scroll(engine.collection, with_vectors=True)
                self.assertEqual(set(points[0].vector),
                                 {"video", "description_vector", "transcript_vector", "subtitles_vector"})
                embedder_cls.return_value.encode.assert_any_call(text="a red boat")
                embedder_cls.return_value.encode.assert_any_call(text="spoken words")
                embedder_cls.return_value.encode.assert_any_call(text="subtitle words")
                transcriber_cls.return_value.transcribe.assert_called_once_with("/video.mp4")
                self.assertEqual(engine.search("spoken")[0]["transcript"], "spoken words")
                self.assertEqual(engine.search("subtitle")[0]["subtitles"], "subtitle words")

                subtitle_cls.return_value.extract.side_effect = ValueError("image-based subtitle")
                engine.index(["video.mp4"])
                result = engine.search("spoken")[0]
                self.assertEqual(result["transcript_source"], "audio")
                self.assertEqual(result["subtitles"], "")
                points, _ = engine.client.scroll(engine.collection, with_vectors=True)
                self.assertNotIn("subtitles_vector", points[0].vector)
                self.assertEqual(engine.search("subtitle")[0]["subtitles"], "")
                self.assertEqual(transcriber_cls.return_value.transcribe.call_count, 2)
            finally:
                engine.close()

    def test_search_reuses_cache_and_releases_it_before_visual_description(self):
        from search_engine import WeMMSearch

        with tempfile.TemporaryDirectory() as temp, patch("search_engine.Transcriber"), \
             patch("search_engine.VisualDescriber") as describer:
            engine = WeMMSearch(db_path=str(Path(temp) / "db"))
            engine.embedding_cache = MagicMock()
            embedder = engine.embedding_cache.get.return_value
            embedder.encode.return_value = FakeTensor(0)
            describer.return_value.describe.return_value = "scene"
            try:
                engine.search("one")
                engine.search("two")
                self.assertEqual(engine.embedding_cache.get.call_count, 2)
                embedder.flush.assert_not_called()
                engine.search(image="reference.jpg")
                engine.embedding_cache.release.assert_called_once()
            finally:
                engine.close()

    def test_multimodal_search(self):
        from qdrant_client import models
        from search_engine import WeMMSearch

        with tempfile.TemporaryDirectory() as temp, \
             patch("search_engine.WeMMEmbedder") as embedder_cls, \
             patch("search_engine.Transcriber") as transcriber_cls, \
             patch("search_engine.VisualDescriber") as describer_cls:
            embedder = embedder_cls.return_value
            embedder.encode.return_value = FakeTensor(0)
            transcriber = transcriber_cls.return_value
            transcriber.transcribe.return_value = "royal palace"
            describer_cls.return_value.describe.return_value = "royal palace"
            engine = WeMMSearch(db_path=str(Path(temp) / "db"))
            try:
                engine.client.upsert(engine.collection, points=[models.PointStruct(
                    id=1, vector={"video": FakeTensor(0).tolist()},
                    payload={"video_id": "one", "transcript": "royal palace",
                             "description": "red boat", "start": 0, "end": 10},
                )])

                with patch.object(engine.client, "query_points", wraps=engine.client.query_points) as query_points:
                    self.assertEqual(len(engine.search("palace")), 1)
                    self.assertEqual(len(query_points.call_args.kwargs["prefetch"]), 7)
                    self.assertEqual({p.using for p in query_points.call_args.kwargs["prefetch"]}, {
                        "video", "description_vector", "transcript_vector", "subtitles_vector",
                        "description", "transcript", "subtitles",
                    })
                embedder.encode.assert_called_once_with(text="palace")
                embedder.encode.reset_mock()
                self.assertEqual(len(engine.search(image="reference.jpg")), 1)
                embedder.encode.assert_any_call(image="reference.jpg")
                embedder.encode.assert_any_call(text="royal palace")
                describer_cls.return_value.describe.assert_called_with(image="reference.jpg")
                embedder.encode.reset_mock()
                self.assertEqual(len(engine.search(video="reference.mp4")), 1)
                embedder.encode.assert_any_call(video="reference.mp4")
                embedder.encode.assert_any_call(text="royal palace")
                describer_cls.return_value.describe.assert_called_with(video="reference.mp4")

                embedder.encode.reset_mock()
                self.assertEqual(len(engine.search(audio="question.wav", video_id="one")), 1)
                transcriber.transcribe.assert_called_with("question.wav", timestamps=False)
                embedder.encode.assert_called_once_with(text="royal palace")

                embedder.encode.reset_mock()
                self.assertEqual(len(engine.search("boat", image="reference.jpg", video="reference.mp4",
                                                   audio="question.wav")), 1)
                embedder.encode.assert_any_call(text="boat royal palace", image="reference.jpg",
                                                video="reference.mp4")
                embedder.encode.assert_any_call(text="boat royal palace royal palace royal palace")

                # Visual and text searches use their respective query embeddings.
                embedder.encode.side_effect = lambda **kwargs: FakeTensor(1 if "image" in kwargs else 0)
                with patch.object(engine.client, "query_points", wraps=engine.client.query_points) as query_points:
                    engine.search(image="reference.jpg", video_id="one")
                    prefetch = {p.using: p for p in query_points.call_args.kwargs["prefetch"]}
                    self.assertEqual(prefetch["video"].query, FakeTensor(1).tolist())
                    for field in ("description_vector", "transcript_vector", "subtitles_vector"):
                        self.assertEqual(prefetch[field].query, FakeTensor(0).tolist())
                        self.assertIsNotNone(prefetch[field].filter)
                embedder.encode.side_effect = None
                embedder.encode.reset_mock()
                with self.assertRaises(ValueError):
                    engine.search()
                transcriber.transcribe.return_value = " "
                with self.assertRaisesRegex(ValueError, "no recognized speech"):
                    engine.search(audio="silent.wav")
            finally:
                engine.close()

    def test_index_search_and_reindex(self):
        from search_engine import WeMMSearch
        from qdrant_client import models

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            video = root / "video.mp4"
            silent = root / "silent.mp4"
            video.write_bytes(b"video contents")
            silent.write_bytes(b"different video contents")
            chunk_count = [2]

            def make_chunks(source, _overlap, output_dir, **_kwargs):
                output_dir.mkdir(parents=True)
                count = chunk_count[0] if source == video else 1
                chunks = []
                for i in range(count):
                    clip = output_dir / f"chunk_{i:04d}.mp4"
                    clip.write_bytes(b"test clip")
                    chunks.append({"path": str(clip), "start": i * 8, "end": i * 8 + 10})
                return chunks

            with patch("search_engine.WeMMEmbedder") as embedder_cls, \
                 patch("search_engine.Transcriber") as transcriber_cls, \
                 patch("search_engine.VisualDescriber") as describer_cls, \
                 patch("search_engine.SubtitleExtractor") as subtitle_cls, \
                 patch("search_engine.chunk_video", side_effect=make_chunks) as split, \
                 patch("video_utils.subprocess.run", side_effect=lambda command, **kwargs: MagicMock(
                     stdout=json.dumps({"format": {"duration": "18"}, "streams": [
                         {"codec_type": "video"}, *([{"codec_type": "audio"}] if Path(command[-1]) == video else [])
                     ]})
                 )):
                embedder = embedder_cls.return_value
                embedder.encode.side_effect = lambda **kwargs: FakeTensor(
                    1 if kwargs.get("video", "").endswith("chunk_0001.mp4") else 0
                )
                transcriber = transcriber_cls.return_value
                describer_cls.return_value.describe.return_value = "visual scene"
                describer_cls.return_value.describe_chunks.side_effect = lambda chunks, **kwargs: [
                    {"start": chunk["start"], "end": chunk["end"], "text": "visual scene"} for chunk in chunks
                ]
                transcriber.transcribe.return_value = [
                    {"start": 7, "end": 9, "text": "Royal palace"},
                    {"start": 13, "end": 15, "text": "Stockholm harbour"},
                ]
                engine = WeMMSearch(db_path=str(root / "db"), chunks_dir=str(root / "chunks"), max_duration=12)
                try:
                    indexed = engine.index([str(video), str(silent)])
                    self.assertEqual([v["chunks"] for v in indexed], [2, 1])
                    transcriber.transcribe.assert_called_once_with(str(video))
                    video_id = indexed[0]["video_id"]
                    self.assertEqual(video_id, hashlib.sha256(video.read_bytes()).hexdigest())
                    dense = engine.search("palace", video_id=video_id)
                    self.assertEqual(len(dense), 2)
                    self.assertEqual(dense[0]["start"], 0)
                    self.assertEqual((dense[0]["chunk_duration"], dense[0]["overlap"]), (12, 2))
                    self.assertEqual(dense[0]["transcript"], "Royal palace")
                    self.assertEqual(dense[0]["description"], "visual scene")
                    self.assertEqual(dense[0]["transcript_source"], "audio")
                    self.assertEqual(dense[1]["transcript"], "Royal palace Stockholm harbour")
                    self.assertEqual(len(dense[1]["transcript_segments"]), 2)
                    self.assertTrue(all(result["video_id"] == video_id for result in dense))
                    self.assertEqual(len(engine.search("harbour", video_id=video_id)), 2)
                    self.assertEqual(len(engine.search("palace", video_id=video_id)), 2)
                    subtitle_cls.return_value.extract.assert_not_called()
                    self.assertEqual(engine.client.count(engine.collection).count, 3)

                    # Re-indexing saves new clips without overwriting the old ones.
                    with patch.object(engine.client, "delete", wraps=engine.client.delete) as delete:
                        engine.index([str(video)])
                        delete.assert_not_called()
                    self.assertEqual(split.call_count, 3)
                    self.assertTrue(Path(dense[0]["chunk_path"]).is_file())
                    reindexed = engine.search("palace", video_id=video_id)
                    self.assertNotEqual(dense[0]["chunk_path"], reindexed[0]["chunk_path"])
                    self.assertTrue(Path(reindexed[0]["chunk_path"]).is_file())

                    # Old points outside the new set are removed, including older entries.
                    engine.client.upsert(engine.collection, points=[models.PointStruct(
                        id=str(uuid4()), vector={"video": FakeTensor(0).tolist()},
                        payload={"video_id": video_id},
                    )])
                    with patch.object(engine.client, "delete", wraps=engine.client.delete) as delete:
                        engine.index([str(video)])
                        delete.assert_called_once()
                    self.assertEqual(engine.client.count(engine.collection).count, 3)

                    # Changed chunk settings remove stale points only for this video.
                    chunk_count[0] = 1
                    with patch.object(engine.client, "delete", wraps=engine.client.delete) as delete:
                        engine.index([str(video)])
                        delete.assert_called_once()
                    self.assertEqual(split.call_count, 5)
                    self.assertEqual(engine.client.count(engine.collection).count, 2)
                    changed = engine.search("palace", video_id=video_id)
                    self.assertEqual(len(changed), 1)
                    self.assertEqual((changed[0]["chunk_duration"], changed[0]["overlap"]), (12, 2))

                    # Moving a video preserves its ID and updates the stored path.
                    points_before, _ = engine.client.scroll(engine.collection, with_payload=False)
                    moved_video = root / "moved.mp4"
                    video.rename(moved_video)
                    video = moved_video
                    moved = engine.index([str(video)])
                    points_after, _ = engine.client.scroll(engine.collection, with_payload=False)
                    self.assertEqual(moved[0]["video_id"], video_id)
                    self.assertEqual(split.call_count, 6)
                    self.assertEqual({point.id for point in points_before}, {point.id for point in points_after})
                    self.assertEqual(engine.search("palace", video_id=video_id)[0]["video_path"], str(video))

                    # A failed embedding leaves the previous indexed data intact.
                    engine.overlap = 1
                    embedder.encode.side_effect = RuntimeError("embedding failed")
                    with self.assertRaisesRegex(RuntimeError, "embedding failed"):
                        engine.index([str(video)])
                    self.assertEqual(engine.client.count(engine.collection).count, 2)
                finally:
                    engine.close()

                # The local database survives closing and reopening.
                embedder.encode.side_effect = lambda **kwargs: FakeTensor(0)
                engine = WeMMSearch(db_path=str(root / "db"), chunks_dir=str(root / "chunks"))
                try:
                    self.assertEqual(engine.client.count(engine.collection).count, 2)
                    self.assertEqual(len(engine.search("palace", video_id=video_id)), 1)
                    engine.client.create_collection(
                        "other_model", vectors_config=models.VectorParams(size=2, distance=models.Distance.COSINE)
                    )
                finally:
                    engine.close()

                # Recreating WeMM clears its points but leaves other collections alone.
                engine = WeMMSearch(db_path=str(root / "db"), recreate_collection=True,
                                    chunks_dir=str(root / "chunks"))
                try:
                    self.assertEqual(engine.client.count(engine.collection).count, 0)
                    self.assertTrue(engine.client.collection_exists("other_model"))
                finally:
                    engine.close()


if __name__ == "__main__":
    unittest.main()
