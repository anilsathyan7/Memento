"""Collection compatibility checks for the fixed WeMM embedding model."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from qdrant_client import QdrantClient, models
from search_engine import WeMMSearch


class EmbeddingCollectionTests(unittest.TestCase):
    def test_rejects_mismatched_model_metadata_without_modifying_index(self):
        with tempfile.TemporaryDirectory() as temp:
            client = QdrantClient(path=temp)
            client.create_collection("custom", vectors_config={
                name: models.VectorParams(size=2048, distance=models.Distance.COSINE)
                for name in ("video", "description_vector", "transcript_vector", "subtitles_vector")
            }, metadata={"embedding_model": "omni", "model_id": "another-model"})
            client.upsert("custom", [models.PointStruct(id=1, vector={"video": [1.0] + [0.0] * 2047})])
            client.close()
            with patch("search_engine.Transcriber"):
                with self.assertRaisesRegex(ValueError, "embedding model metadata"):
                    WeMMSearch(db_path=temp, collection_name="custom", recreate_collection=True)
            client = QdrantClient(path=temp)
            try:
                self.assertEqual(client.count("custom").count, 1)
            finally:
                client.close()
