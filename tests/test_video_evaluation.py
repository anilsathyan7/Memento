"""Tests for the evaluation dataset and known-positive metrics."""

import csv
from argparse import Namespace
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import video_evaluation as evaluation


def query(query_id, text):
    return {"query_id": query_id, "text": text, "modalities": "text", "image_path": "",
            "video_path": "", "audio_path": ""}


def chunk(video, video_id, path, start, end, split="auto"):
    return {"video_path": video, "video_id": video_id, "chunk_path": path,
            "start": start, "end": end, "split_mode": split}


def judgment(query_id, video, start, end, relevance="1"):
    return {"query_id": query_id, "video_path": video, "start_seconds": start,
            "end_seconds": end, "relevance": relevance}


class FakeEngine:
    def __init__(self, chunks, results=None):
        self.collection = "test"
        self.client = self
        self.chunks = chunks
        self.results = results or {}
        self.search_calls = []
        self.closed = False

    def scroll(self, collection, **kwargs):
        return [SimpleNamespace(payload=payload) for payload in self.chunks], None

    def _query_text(self, text, audio):
        return " ".join(part for part in (text, "spoken words" if audio else None) if part)

    def search(self, text, **kwargs):
        self.search_calls.append((text, kwargs))
        result = self.results.get(text, [])
        if isinstance(result, BaseException):
            raise result
        return result

    def close(self):
        self.closed = True


class VideoEvaluationTests(unittest.TestCase):
    def test_qrels_map_intervals_to_overlapping_chunks_across_videos(self):
        sources = ['/tmp/v1.mp4', '/tmp/v2.mp4']
        chunks = [chunk(sources[0], 'v1', '/tmp/a.mp4', 0, 10),
                  chunk(sources[0], 'v1', '/tmp/b.mp4', 10, 20),
                  chunk(sources[0], 'v1', '/tmp/c.mp4', 20, 30),
                  chunk(sources[1], 'v2', '/tmp/d.mp4', 0, 10)]
        labels, ids = evaluation.prepare_labels(FakeEngine(chunks), [
            judgment('Q1', sources[0], 8, 11), judgment('Q1', sources[1], 3, 4),
            judgment('Q1', sources[0], 0, 10, relevance='0'),
            judgment('Q1', sources[0], 20, 30, relevance='0'),
            judgment('Q2', sources[0], 20, 30, relevance='0')], sources)
        self.assertEqual(labels, {'Q1': {'/tmp/a.mp4': 2, '/tmp/b.mp4': 2, '/tmp/d.mp4': 2, '/tmp/c.mp4': 0},
                                  'Q2': {'/tmp/c.mp4': 0}})
        self.assertEqual(evaluation.known_positive_rank({'query_id': 'Q1', 'results': [
            {'chunk_path': '/tmp/c.mp4'}, {'chunk_path': '/tmp/a.mp4'}]}, labels), 2)
        self.assertEqual(evaluation.known_positive_rank({'query_id': 'Q2', 'results': []}, labels), 'No positive label')
        self.assertEqual(ids, ['v1', 'v2'])
        chunks[0]['split_mode'] = 'uniform'
        with self.assertRaisesRegex(ValueError, 'different chunking'):
            evaluation.prepare_labels(FakeEngine(chunks), [judgment('Q1', sources[0], 8, 11)], sources)

    def test_rank_metrics_exclude_unjudged_queries_and_report_errors(self):
        queries = [query('Q1', 'one'), query('Q2', 'two'), query('Q3', 'error'), query('Q4', 'unknown')]
        labels = {'Q1': {'/tmp/relevant.mp4': 1}, 'Q2': {'/tmp/other.mp4': 1}, 'Q3': {'/tmp/third.mp4': 1}}
        engine = FakeEngine([], {'one': [{'chunk_path': '/tmp/no.mp4'}, {'chunk_path': '/tmp/relevant.mp4'}],
                                 'two': [], 'error': RuntimeError('search failed'),
                                 'unknown': [{'chunk_path': '/tmp/other.mp4'}]})
        with self.assertLogs(evaluation.logger, level='ERROR'):
            report = evaluation.evaluate_queries(engine, queries, labels, ['v1'])
        self.assertEqual((report['queries_attempted'], report['queries_scored'], report['excluded_no_positive'],
                          report['search_errors']), (4, 2, 1, 1))
        self.assertEqual(report['metrics']['hit_rate@1'], 0)
        self.assertEqual(report['metrics']['hit_rate@4'], 0.5)
        self.assertEqual(report['metrics']['mrr@4'], 0.25)

    def test_precision_recall_and_ndcg_use_result_order(self):
        labels = {'Q1': {'/tmp/a.mp4': 1, '/tmp/b.mp4': 1, '/tmp/c.mp4': 0}}
        scores = evaluation.score_rankings(labels, {'Q1': ['/tmp/c.mp4', '/tmp/a.mp4']})
        self.assertAlmostEqual(scores['precision@4'], 0.25)
        self.assertAlmostEqual(scores['recall@4'], 0.5)
        self.assertAlmostEqual(scores['ndcg@4'], 0.3868528, places=5)

    def test_graded_ndcg_prefers_clear_matches_over_weak_ones(self):
        source = '/tmp/v.mp4'
        chunks = [chunk(source, 'v', '/tmp/clear.mp4', 0, 5),
                  chunk(source, 'v', '/tmp/weak.mp4', 5, 10)]
        labels, _ = evaluation.prepare_labels(FakeEngine(chunks), [
            judgment('Q1', source, 1, 2, '1'), judgment('Q1', source, 6, 7, '2')], [source])
        self.assertEqual(labels['Q1'], {'/tmp/clear.mp4': 2, '/tmp/weak.mp4': 1})
        clear_first = evaluation.score_rankings(labels, {'Q1': ['/tmp/clear.mp4', '/tmp/weak.mp4']})
        weak_first = evaluation.score_rankings(labels, {'Q1': ['/tmp/weak.mp4', '/tmp/clear.mp4']})
        self.assertGreater(clear_first['ndcg@4'], weak_first['ndcg@4'])
        self.assertEqual(clear_first['recall@4'], weak_first['recall@4'])

    def test_each_query_opens_and_closes_an_engine_like_the_desktop_worker(self):
        engines = [FakeEngine([], {'one': [{'chunk_path': '/tmp/a.mp4'}]}),
                   FakeEngine([], {'two': [{'chunk_path': '/tmp/b.mp4'}]})]
        with patch('video_evaluation.QwenVideoAnswerer') as answerer:
            answerer.return_value.answer.return_value = {'status': 'found', 'answer': 'ok', 'evidence': []}
            report = evaluation.evaluate_queries(None, [query('Q1', 'one'), query('Q2', 'two')],
                {'Q1': {'/tmp/a.mp4': 1}, 'Q2': {'/tmp/b.mp4': 1}}, ['v1'],
                answer=True, engine_factory=iter(engines).__next__)
        self.assertTrue(all(engine.closed for engine in engines))
        self.assertEqual(report['answer_statuses'], {'found': 2})
        self.assertIsNotNone(report['mean_total_seconds'])
        self.assertTrue(all('total_seconds' in item for item in report['queries']))

    def test_full_run_reads_clean_csvs_and_keeps_unjudged_queries(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            inputs = {
                'queries.csv': ([query('Q1', 'one'), query('Q2', 'two'), query('Q3', 'unknown')],
                                ['query_id', 'text', 'modalities', 'image_path', 'video_path', 'audio_path']),
                'qrels.csv': ([judgment('Q1', '/tmp/v1.mp4', 2, 3), judgment('Q2', '/tmp/v2.mp4', 2, 3)],
                              ['query_id', 'video_path', 'start_seconds', 'end_seconds', 'relevance']),
                'videos.csv': ([{'video_path': '/tmp/v1.mp4'}, {'video_path': '/tmp/v2.mp4'}], ['video_path']),
            }
            for name, (rows, fields) in inputs.items():
                with (folder/name).open('w', encoding='utf8', newline='') as file:
                    writer = csv.DictWriter(file, fieldnames=fields)
                    writer.writeheader(); writer.writerows(rows)
            engine = FakeEngine([chunk('/tmp/v1.mp4', 'v1', '/tmp/a.mp4', 0, 5),
                                 chunk('/tmp/v2.mp4', 'v2', '/tmp/b.mp4', 0, 5)],
                                {'one': [{'chunk_path': '/tmp/a.mp4'}], 'two': [{'chunk_path': '/tmp/b.mp4'}],
                                 'unknown': []})
            args = Namespace(queries=str(folder/'queries.csv'), qrels=str(folder/'qrels.csv'),
                             videos=str(folder/'videos.csv'), db_path=str(folder/'db'), collection_name='test',
                             index=False, query_limit=0, answer=False, output=str(folder/'report.json'), resume=False)
            with patch.object(evaluation, 'DATA', folder), patch.object(evaluation, 'WeMMSearch', return_value=engine):
                report, path = evaluation.run_evaluation(args)
            self.assertTrue(path.exists())
            self.assertIn('Draft-positive metrics', path.with_suffix('.md').read_text())
            with path.with_suffix('.csv').open(encoding='utf8', newline='') as file:
                self.assertEqual(len(list(csv.DictReader(file))), 3)
            self.assertEqual((report['queries_attempted'], report['queries_scored'], report['excluded_no_positive']), (3, 2, 1))
            self.assertEqual(report['metrics']['hit_rate@1'], 1.0)
            self.assertTrue(engine.closed)



if __name__ == '__main__':
    unittest.main()
