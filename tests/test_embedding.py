import importlib.util
from contextlib import nullcontext
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


class EmbedderTests(unittest.TestCase):


    def test_combined_input_and_video_metadata(self):
        processor = MagicMock()
        processor.apply_chat_template.return_value = "prompt"
        processor.return_value.to.return_value = {"input_ids": "tokens"}
        model = MagicMock()
        model.eval.return_value = model
        model.device = "cuda:0"
        model.embedding.return_value = "embedding"
        vision = MagicMock(return_value=(["image"], [("frames", {"fps": 2})], {"fps": 2}))
        torch = types.SimpleNamespace(
            cuda=types.SimpleNamespace(is_available=lambda: True, is_bf16_supported=lambda: True,
                                       empty_cache=MagicMock()),
            bfloat16="bfloat16", float16="float16", float32="float32", inference_mode=nullcontext,
        )
        transformers = types.SimpleNamespace(
            AutoModel=types.SimpleNamespace(from_pretrained=MagicMock(return_value=model)),
            AutoProcessor=types.SimpleNamespace(from_pretrained=MagicMock(return_value=processor)),
        )
        modules = {"torch": torch, "transformers": transformers,
                   "qwen_vl_utils": types.SimpleNamespace(process_vision_info=vision)}
        spec = importlib.util.spec_from_file_location("embedding_test", Path(__file__).resolve().parents[1] / "multimodal_embedding.py")
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, modules):
            spec.loader.exec_module(module)
            embedder = module.WeMMEmbedder()
            result = embedder.encode(text="a market", image="photo.jpg", video="clip.mp4")
        self.assertEqual(result, "embedding")
        self.assertEqual(transformers.AutoModel.from_pretrained.call_args.kwargs["dtype"], "bfloat16")
        self.assertEqual(transformers.AutoModel.from_pretrained.call_args.kwargs["device_map"], "auto")
        self.assertEqual(transformers.AutoModel.from_pretrained.call_args.kwargs["local_files_only"], module.HF_HUB_OFFLINE)
        self.assertEqual(transformers.AutoProcessor.from_pretrained.call_args.kwargs["local_files_only"], module.HF_HUB_OFFLINE)
        processor.return_value.to.assert_called_once_with("cuda:0")
        model.to.assert_not_called()
        content = processor.apply_chat_template.call_args.args[0][0]["content"]
        self.assertEqual([item["type"] for item in content], ["image", "video", "text"])
        self.assertEqual(processor.call_args.kwargs["video_metadata"], [{"fps": 2}])
        model.embedding.assert_called_once_with(input_ids="tokens")
        with self.assertRaises(ValueError):
            embedder.encode()
        embedder.flush()
        self.assertIsNone(embedder.model)
        self.assertIsNone(embedder.processor)
        torch.cuda.empty_cache.assert_called_once()
        with self.assertRaisesRegex(RuntimeError, "create a new WeMMEmbedder"):
            embedder.encode(text="a market")
        torch.cuda.is_available = lambda: False
        module.WeMMEmbedder()
        self.assertEqual(transformers.AutoModel.from_pretrained.call_args.kwargs["dtype"], "float32")


if __name__ == "__main__":
    unittest.main()
