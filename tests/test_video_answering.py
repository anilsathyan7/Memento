import importlib.util
import json
import unittest
from unittest.mock import MagicMock, patch


@unittest.skipUnless(all(importlib.util.find_spec(name) for name in ("torch", "transformers")),
                     "Model dependencies are not installed")
class VideoAnswererTests(unittest.TestCase):
    def test_answerer_base_requires_a_model_implementation(self):
        from video_answering import BaseVideoAnswerer, QwenVideoAnswerer, VideoAnswerer

        with self.assertRaises(TypeError):
            BaseVideoAnswerer()
        self.assertTrue(issubclass(QwenVideoAnswerer, BaseVideoAnswerer))
        self.assertIs(VideoAnswerer, QwenVideoAnswerer)






    def test_qwen_resolution_limit_accounts_for_frame_count_and_aspect_ratio(self):
        import torch
        from video_answering import QwenVideoAnswerer

        answerer = QwenVideoAnswerer.__new__(QwenVideoAnswerer)
        answerer.max_frames = 128
        answerer.max_video_resolution = 800
        answerer.video_fps = 1
        answerer.model = MagicMock()
        answerer.model.generate.return_value = torch.tensor([[1, 2, 3]])
        answerer.processor = MagicMock()
        answerer.processor.video_processor.min_frames = 4
        answerer.processor.apply_chat_template.return_value.to.return_value = {"input_ids": torch.tensor([[1, 2]])}
        answerer.processor.tokenizer.decode.return_value = "answer"
        with patch("video_answering._video_metadata", side_effect=[(1920, 1080, 300, 30),
                                                                   (1080, 1920, 150, 30)]):
            answerer.generate("Find the scene", candidates=[{"chunk_path": "wide.mp4"},
                                                            {"chunk_path": "tall.mp4"}])
        size = answerer.processor.apply_chat_template.call_args.kwargs["processor_kwargs"]["videos_kwargs"]["size"]
        self.assertEqual(size, {"shortest_edge": 4096, "longest_edge": 5 * 800 * 450})
        call = answerer.processor.apply_chat_template.call_args
        self.assertEqual(call.kwargs["processor_kwargs"]["videos_kwargs"]["fps"], 1)
        self.assertEqual([item["fps"] for item in call.args[0][0]["content"] if item["type"] == "video"], [1, 1])

    def test_qwen_fp8_loads_with_matching_processor_and_frame_limit(self):
        import torch
        from video_answering import QWEN_VISION_MODEL, QwenVideoAnswerer

        with patch("video_answering.torch.cuda.is_available", return_value=True), \
             patch("video_answering.AutoConfig.from_pretrained") as config, \
             patch("video_answering.AutoProcessor.from_pretrained") as processor, \
             patch("video_answering.AutoModelForImageTextToText.from_pretrained") as model:
            config.return_value.quantization_config = {"ignored_layers": ["model.visual", "lm_head"]}
            answerer = QwenVideoAnswerer(max_frames=16)
            self.assertEqual(answerer.processor.video_processor.max_frames, 16)
            self.assertEqual(processor.call_args.args[0], QWEN_VISION_MODEL)
            self.assertEqual(model.call_args.args[0], QWEN_VISION_MODEL)
            self.assertEqual(model.call_args.kwargs["config"].quantization_config["modules_to_not_convert"],
                             ["model.visual", "lm_head"])
            self.assertEqual(model.call_args.kwargs["device_map"], "cuda:0")
            self.assertEqual(model.call_args.kwargs["dtype"], torch.bfloat16)

    def test_qwen_checks_frame_limit_and_cuda_before_loading(self):
        from video_answering import QwenVideoAnswerer

        with patch("video_answering.torch.cuda.is_available", return_value=False), \
             patch("video_answering.AutoProcessor.from_pretrained") as processor:
            with self.assertRaisesRegex(ValueError, "frames must be positive"):
                QwenVideoAnswerer(max_frames=0)
            with self.assertRaisesRegex(RuntimeError, "compatible CUDA GPU"):
                QwenVideoAnswerer()
            processor.assert_not_called()

    def test_qwen_uses_shared_candidates_and_returns_structured_evidence(self):
        import torch
        from video_answering import QwenVideoAnswerer

        answerer = QwenVideoAnswerer.__new__(QwenVideoAnswerer)
        answerer.max_frames = 128
        answerer.video_fps = 2
        answerer.processor = MagicMock()
        answerer.processor.apply_chat_template.return_value.to.return_value = {"input_ids": torch.tensor([[1, 2]])}
        answerer.processor.tokenizer.decode.return_value = json.dumps({
            "status": "found", "answer": "A boat appears.", "evidence": [
                {"source_id": 1, "explanation": "A boat is visible.", "moment_offset_seconds": 2.0}]})
        answerer.model = MagicMock()
        answerer.model.generate.return_value = torch.tensor([[1, 2, 3]])
        result = answerer.answer([{"chunk_path": "clip.mp4", "start": 10, "end": 20, "score": 1.25}], "Where is the boat?")
        self.assertEqual(result["evidence"][0]["estimated_time"], 12.0)
        call = answerer.processor.apply_chat_template.call_args
        content = call.args[0][0]["content"]
        self.assertIn("Candidate [1]", content[1]["text"])
        self.assertIn("Search ranking score: 1.25", content[1]["text"])
        self.assertEqual(content[2]["video"], "clip.mp4")
        self.assertFalse(call.kwargs["enable_thinking"])
        self.assertEqual(call.kwargs["processor_kwargs"], {"videos_kwargs": {
            "fps": 2.0, "do_sample_frames": True,
            "size": {"shortest_edge": 4096, "longest_edge": 20 * 768 * 32 * 32}}})
        self.assertEqual(answerer.model.generate.call_args.kwargs["max_new_tokens"], 4096)

    def test_thinking_returns_only_final_answer_and_rejects_incomplete_output(self):
        import torch
        from video_answering import QwenVideoAnswerer

        answerer = QwenVideoAnswerer.__new__(QwenVideoAnswerer)
        answerer.max_frames = 128
        answerer.video_fps = 2
        answerer.thinking = True
        answerer.processor = MagicMock()
        answerer.processor.apply_chat_template.return_value.to.return_value = {"input_ids": torch.tensor([[1, 2]])}
        answerer.processor.tokenizer.encode.return_value = [99]
        answerer.processor.tokenizer.decode.return_value = '{"status":"found"}'
        answerer.model = MagicMock()
        answerer.model.generate.return_value = torch.tensor([[1, 2, 11, 12, 99, 42, 43]])
        self.assertEqual(answerer.generate("Find the scene"), '{"status":"found"}')
        self.assertEqual(answerer.processor.tokenizer.decode.call_args.args[0].tolist(), [42, 43])
        self.assertTrue(answerer.processor.apply_chat_template.call_args.kwargs["enable_thinking"])
        answerer.model.generate.return_value = torch.tensor([[1, 2, 11, 12]])
        with self.assertRaisesRegex(RuntimeError, "did not finish thinking"):
            answerer.generate("Find the scene")

    def test_answer_processes_candidates_and_preserves_sources(self):
        from video_answering import QwenVideoAnswerer

        answerer = QwenVideoAnswerer.__new__(QwenVideoAnswerer)
        candidates = [
            {"chunk_path": "first.mp4", "video_id": "video-1", "start": 20, "end": 30, "transcript": "A cat"},
            {"chunk_path": "second.mp4", "video_id": "video-1", "start": 8, "end": 18, "subtitles": "A dog"},
        ]
        model_response = json.dumps({"status": "found", "answer": "A dog [2].",
                                     "evidence": [{"source_id": 2, "explanation": "A dog appears.",
                                                   "moment_offset_seconds": 3.25}]})
        with patch.object(answerer, "generate", return_value=model_response) as generate:
            result = answerer.answer(candidates, "Find the dog", image="reference.jpg")
        self.assertEqual(result["answer"], "A dog [2].")
        self.assertEqual(result["status"], "found")
        self.assertEqual(result["evidence"], [{"source_id": 2, "explanation": "A dog appears.",
                                                "start": 8, "end": 18, "estimated_time": 11.25}])
        self.assertEqual([item["source_id"] for item in result["sources"]], [1, 2])
        self.assertEqual(result["sources"][1]["start"], 8)
        generate.assert_called_once()
        self.assertEqual(generate.call_args.kwargs["candidates"], candidates)
        self.assertEqual(generate.call_args.kwargs["image"], "reference.jpg")
        self.assertIn("Every frame from that clip belongs to the same candidate ID", generate.call_args.args[0])
        self.assertIn("when the requested event or supporting", generate.call_args.args[0])
        self.assertIn("elapsed seconds from the start of", generate.call_args.args[0])
        self.assertIn("JSON number, not an MM:SS or HH:MM:SS string", generate.call_args.args[0])

        self.assertEqual(answerer.answer([], "question")["sources"], [])
        with self.assertRaisesRegex(ValueError, "chunk_path"):
            answerer.answer([{}], "question")
        with self.assertRaises(ValueError):
            answerer.answer(candidates)

    def test_missing_or_invalid_source_timestamps_are_not_invented(self):
        from video_answering import source_time_range

        for candidate in ({}, {"start": 0, "end": None}, {"start": 8, "end": 2},
                          {"start": float("nan"), "end": 10}, {"start": True, "end": 10}):
            with self.subTest(candidate=candidate):
                self.assertEqual(source_time_range(candidate), "unavailable")

    def test_structured_output_handles_missing_times_and_invalid_model_output(self):
        from video_answering import parse_structured_answer

        sources = [{"source_id": 1, "chunk_path": "clip.mp4"}]
        valid = {"status": "found", "answer": "A dog [1].",
                 "evidence": [{"source_id": 1, "explanation": "A dog is visible.",
                               "start": 999, "end": 1000}]}
        result = parse_structured_answer("```json\n" + json.dumps(valid) + "\n```", sources)
        self.assertEqual(result["evidence"][0]["start"], None)
        self.assertEqual(result["evidence"][0]["end"], None)
        self.assertEqual(result["sources"], sources)
        for response in ("not json", json.dumps({**valid, "evidence": []}),
                         json.dumps({**valid, "evidence": [{"source_id": 2, "explanation": "Dog"}]}),
                         json.dumps({**valid, "answer": "A dog [2]."})):
            with self.subTest(response=response):
                result = parse_structured_answer(response, sources)
                self.assertEqual(result["status"], "unstructured")
                self.assertEqual(result["answer"], response)
                self.assertEqual(result["evidence"], [])

        no_match = json.dumps({"status": "insufficient_evidence", "answer": "Not enough evidence.", "evidence": []})
        self.assertEqual(parse_structured_answer(no_match, sources)["status"], "insufficient_evidence")

        timed_sources = [{"start": 555.554970791, "end": 559.909320562}]
        wrong_range = json.dumps({"status": "found", "answer": "From 00:09:15.555 to 00:09:30.053 [1].",
                                  "evidence": [{"source_id": 1, "explanation": "Museum visible."}]})
        result = parse_structured_answer(wrong_range, timed_sources)
        self.assertEqual(result["status"], "inconsistent_timestamps")
        self.assertEqual(result["evidence"][0]["end"], timed_sources[0]["end"])

    def test_estimated_moment_is_converted_and_validated(self):
        from video_answering import parse_structured_answer

        sources = [{"start": 20, "end": 30}, {"start": 50, "end": 60}]
        response = {"status": "found", "answer": "The boat appears [1].", "evidence": [
            {"source_id": 1, "explanation": "A boat is visible.", "moment_offset_seconds": 4.25},
            {"source_id": 2, "explanation": "Another boat is visible.", "moment_offset_seconds": 0},
        ]}
        parsed = parse_structured_answer(json.dumps(response), sources)
        self.assertEqual(parsed["status"], "found")
        self.assertEqual(parsed["evidence"][0]["estimated_time"], 24.25)
        self.assertEqual(parsed["evidence"][1]["estimated_time"], 50.0)
        self.assertEqual((parsed["evidence"][0]["start"], parsed["evidence"][0]["end"]), (20, 30))
        self.assertEqual(parsed["sources"], sources)

        for offset in (-1, 10, 20, float("nan"), float("inf"), True, "4", [], {}):
            with self.subTest(offset=offset):
                invalid = {**response, "evidence": [{"source_id": 1, "explanation": "Boat",
                                                     "moment_offset_seconds": offset}]}
                parsed = parse_structured_answer(json.dumps(invalid), sources)
                self.assertEqual(parsed["status"], "found")
                self.assertIsNone(parsed["evidence"][0]["estimated_time"])

        missing = {**response, "evidence": [{"source_id": 1, "explanation": "Boat", "estimated_time": 999}]}
        self.assertIsNone(parse_structured_answer(json.dumps(missing), sources)["evidence"][0]["estimated_time"])
        uncertain = {**response, "evidence": [{"source_id": 1, "explanation": "Boat",
                                                "moment_offset_seconds": 3}]}
        self.assertIsNone(parse_structured_answer(json.dumps(uncertain), [{}])["evidence"][0]["estimated_time"])








if __name__ == "__main__":
    unittest.main()
