import importlib.util
import io
import unittest
from unittest.mock import MagicMock, patch


@unittest.skipUnless(all(importlib.util.find_spec(name) for name in ("torch", "transformers")),
                     "Model dependencies are not installed")
class VisualDescriberTests(unittest.TestCase):
    def test_flush_releases_model_references(self):
        from visual_description import VisualDescriber

        describer = VisualDescriber.__new__(VisualDescriber)
        describer.model = object()
        describer.processor = object()
        with patch("visual_description.torch.cuda.is_available", return_value=True), \
             patch("visual_description.torch.cuda.empty_cache") as empty_cache:
            describer.flush()
            empty_cache.assert_called_once()
        self.assertIsNone(describer.model)
        self.assertIsNone(describer.processor)
        with self.assertRaisesRegex(RuntimeError, "create a new VisualDescriber"):
            describer.describe(image="reference.jpg")

    def test_describe_chunks_keeps_timestamps_and_order(self):
        from visual_description import VisualDescriber

        describer = VisualDescriber.__new__(VisualDescriber)
        chunks = [
            {"path": "first.mp4", "start": 0, "end": 10},
            {"path": "second.mp4", "start": 8, "end": 18},
        ]
        with patch.object(describer, "describe", side_effect=["first scene", "second scene"]) as describe, \
             patch("sys.stderr", new_callable=io.StringIO) as progress:
            self.assertEqual(describer.describe_chunks(chunks, show_progress=True), [
                {"start": 0, "end": 10, "text": "first scene"},
                {"start": 8, "end": 18, "text": "second scene"},
            ])
            self.assertIn("2/2", progress.getvalue())
            self.assertEqual([call.kwargs["video"] for call in describe.call_args_list],
                             ["first.mp4", "second.mp4"])

    def test_image_and_video_descriptions(self):
        import torch
        from visual_description import HF_HUB_OFFLINE, VisualDescriber

        class Inputs(dict):
            def to(self, device):
                self.device = device
                return self

        inputs = Inputs(input_ids=torch.tensor([[1, 2]]))
        processor = MagicMock()
        processor.apply_chat_template.return_value = inputs
        processor.batch_decode.return_value = [" A boat on water. "]
        model = MagicMock()
        model.device = "cpu"
        model.eval.return_value = model
        model.generate.return_value = torch.tensor([[1, 2, 3, 4]])

        with patch("visual_description.load_video", return_value=("frames", "metadata")) as load_video, \
             patch("visual_description.AutoProcessor.from_pretrained", return_value=processor) as load_processor, \
             patch("visual_description.AutoModelForImageTextToText.from_pretrained", return_value=model) as load_model:
            describer = VisualDescriber(num_frames=4)
            self.assertEqual(load_processor.call_args.kwargs["local_files_only"], HF_HUB_OFFLINE)
            self.assertEqual(load_model.call_args.kwargs["local_files_only"], HF_HUB_OFFLINE)
            self.assertEqual(describer.describe(image="boat.jpg"), "A boat on water.")
            messages = processor.apply_chat_template.call_args.args[0]
            self.assertEqual(messages[0]["content"][0], {"type": "image", "path": "boat.jpg"})
            self.assertIn("clearly readable text", messages[0]["content"][1]["text"])
            self.assertFalse(processor.apply_chat_template.call_args.kwargs["enable_thinking"])
            self.assertNotIn("num_frames", processor.apply_chat_template.call_args.kwargs)
            self.assertEqual(inputs.device, "cpu")
            self.assertEqual(processor.batch_decode.call_args.args[0].tolist(), [[3, 4]])

            self.assertEqual(describer.describe(video="boat.mp4"), "A boat on water.")
            messages = processor.apply_chat_template.call_args.args[0]
            self.assertEqual(messages[0]["content"][0], {"type": "video", "video": "frames"})
            load_video.assert_called_once_with("boat.mp4", num_frames=4, backend="torchcodec")
            self.assertEqual(processor.apply_chat_template.call_args.kwargs["video_metadata"], "metadata")
            self.assertFalse(processor.apply_chat_template.call_args.kwargs["do_sample_frames"])
            with self.assertRaises(ValueError):
                describer.describe()
            with self.assertRaises(ValueError):
                describer.describe(image="boat.jpg", video="boat.mp4")
            with self.assertRaises(ValueError):
                VisualDescriber(num_frames=0)


if __name__ == "__main__":
    unittest.main()
