"""Checks for the independent evaluation snapshot and batched descriptions."""

from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import torch
from qdrant_client import QdrantClient, models

import eval_data.prepare_index as preparation


class EvaluationPreparationTests(unittest.TestCase):
    def test_index_resumes_completed_points_and_replaces_description_vectors(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            index = root / 'index'
            ready = root / 'index_ready.json'
            vector = [1.0] + [0.0] * 2047
            config = {name: models.VectorParams(size=2048, distance=models.Distance.COSINE)
                      for name in preparation.VECTOR_NAMES}
            client = QdrantClient(path=str(index))
            try:
                client.create_collection(preparation.COLLECTION, vectors_config=config,
                                         metadata={'embedding_model': '2b', 'model_id': preparation.MODEL_ID})
                client.upsert(preparation.COLLECTION, [models.PointStruct(
                    id=1, vector={'video': vector, 'description_vector': vector},
                    payload={'description': 'first updated'})])
            finally:
                client.close()
            points = [SimpleNamespace(id=1, vector={'video': vector}, payload={'description': 'old one'}),
                      SimpleNamespace(id=2, vector={'video': vector}, payload={'description': 'old two'})]
            descriptions = {'1': {'description': 'first updated'}, '2': {'description': 'second updated'}}
            embedder = MagicMock()
            embedder.encode.return_value = torch.tensor(vector)
            with patch.multiple(preparation, INDEX_DB=index, READY=ready), \
                 patch.object(preparation, 'WeMMEmbedder', return_value=embedder):
                preparation.build_index(points, descriptions, {'chunks': 2})
                embedder.encode.assert_called_once_with(text='second updated')
                embedder.flush.assert_called_once()
                self.assertTrue(ready.exists())
            client = QdrantClient(path=str(index))
            try:
                records = preparation.read_points(client, preparation.COLLECTION, vectors=True)
                self.assertEqual({p.id: p.payload['description'] for p in records},
                                 {1: 'first updated', 2: 'second updated'})
                self.assertEqual(records[1].vector['description_vector'], vector)
            finally:
                client.close()

    def test_snapshot_keeps_clips_after_the_original_path_is_removed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            old_db, source_db = root/'old_db', root/'progress/source_index'
            old_clip, source_video = root/'old_clip.mp4', root/'video.mp4'
            old_clip.write_bytes(b'clip')
            source_video.touch()
            (root/'videos.csv').write_text(f'video_path\n{source_video}\n')
            client = QdrantClient(path=str(old_db))
            try:
                client.create_collection('evaluation_auto_2b', vectors_config={
                    'video': models.VectorParams(size=2, distance=models.Distance.COSINE)},
                    metadata={'embedding_model': '2b', 'model_id': preparation.MODEL_ID})
                client.upsert('evaluation_auto_2b', [models.PointStruct(id=1, vector={'video': [1., 0.]},
                    payload={'video_id': 'v1', 'video_path': str(source_video), 'chunk_path': str(old_clip),
                             'split_mode': 'auto', 'chunk_duration': 30, 'overlap': 2})])
            finally:
                client.close()
            with patch.multiple(preparation, DATA=root, PROGRESS=root/'progress', OLD_DB=old_db,
                                SOURCE_DB=source_db, CLIPS=root/'clips', MANIFEST=root/'progress/source.json'), \
                 patch.object(preparation, 'settings', return_value={'model': 'test'}):
                self.assertEqual(preparation.snapshot_source()['chunks'], 1)
                new_clip = root/'clips/v1/1.mp4'
                self.assertTrue(new_clip.exists())
                self.assertEqual(new_clip.stat().st_ino, old_clip.stat().st_ino)
                old_clip.unlink()
                self.assertEqual(new_clip.read_bytes(), b'clip')
                self.assertEqual(preparation.snapshot_source()['chunks'], 1)

    def test_batch_keeps_each_clip_and_description_in_order(self):
        class Inputs(dict):
            def to(self, _device):
                return self

        describer = SimpleNamespace(num_frames=10, processor=MagicMock(), model=MagicMock())
        describer.model.device = 'cpu'
        describer.processor.apply_chat_template.return_value = Inputs(input_ids=torch.tensor([[1, 2], [3, 4]]))
        describer.model.generate.return_value = torch.tensor([[1, 2, 5], [3, 4, 6]])
        describer.processor.batch_decode.return_value = [' first ', ' second ']
        points = [SimpleNamespace(payload={'chunk_path': 'a.mp4'}),
                  SimpleNamespace(payload={'chunk_path': 'b.mp4'})]
        with patch.object(preparation, 'load_video', side_effect=[('frames-a', 'meta-a'), ('frames-b', 'meta-b')]):
            self.assertEqual(preparation.describe_batch(describer, points), ['first', 'second'])
        call = describer.processor.apply_chat_template.call_args
        self.assertEqual(call.args[0][0][0]['content'][0]['video'], 'frames-a')
        self.assertEqual(call.args[0][1][0]['content'][0]['video'], 'frames-b')
        self.assertEqual(call.kwargs['video_metadata'], ['meta-a', 'meta-b'])
        self.assertFalse(call.kwargs['enable_thinking'])
        self.assertEqual(describer.processor.tokenizer.padding_side, 'left')
        self.assertEqual(describer.processor.batch_decode.call_args.args[0].tolist(), [[5], [6]])
