import importlib.util
import io
import json
from pathlib import Path
import runpy
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


class TranscriberTests(unittest.TestCase):
    def test_cli_video_and_query(self):
        model = MagicMock()
        model.transcribe.side_effect = lambda *args, **kwargs: (
            iter([types.SimpleNamespace(start=1.0, end=2.0, text=" Hello ")]), None
        )
        modules = {
            "ctranslate2": types.SimpleNamespace(get_cuda_device_count=lambda: 0),
            "faster_whisper": types.SimpleNamespace(WhisperModel=MagicMock(return_value=model)),
        }
        script = str(Path(__file__).resolve().parents[1] / "speech_transcription.py")
        for path, options in [("video.webm", ["--vad-filter"]), ("query.wav", ["--text-only"]), (None, []), (None, ["--device", "cpu"])]:
            arguments = ["--input", path] if path else []
            with self.subTest(path=path), patch.dict(sys.modules, modules), \
                 patch.object(sys, "argv", [script, *arguments, *options]), \
                 patch("sys.stdout", new_callable=io.StringIO) as output:
                runpy.run_path(script, run_name="__main__")
                if "--text-only" in options:
                    self.assertEqual(output.getvalue().strip(), "Hello")
                else:
                    self.assertEqual(json.loads(output.getvalue())[0]["text"], "Hello")
                self.assertEqual(model.transcribe.call_args.args[0], path or "chunks/chunk_0000.mp4")

    def test_video_and_query_use_one_model(self):
        model = MagicMock()
        model.transcribe.side_effect = lambda *args, **kwargs: (
            iter([
                types.SimpleNamespace(start=1.0, end=2.5, text=" Hello "),
                types.SimpleNamespace(start=3.0, end=4.0, text=" world. "),
            ]),
            None,
        )
        load = MagicMock(return_value=model)
        ctranslate2 = types.SimpleNamespace(get_cuda_device_count=lambda: 1)
        modules = {"ctranslate2": ctranslate2, "faster_whisper": types.SimpleNamespace(WhisperModel=load)}
        spec = importlib.util.spec_from_file_location("transcription_test", Path(__file__).resolve().parents[1] / "speech_transcription.py")
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, modules):
            spec.loader.exec_module(module)
            transcriber = module.Transcriber()
            video = transcriber.transcribe("video.webm", vad_filter=True)
            query = transcriber.transcribe("query.wav", timestamps=False)
        load.assert_called_once_with("small", device="cuda", compute_type="bfloat16",
                                     local_files_only=module.HF_HUB_OFFLINE)
        self.assertEqual(video, [
            {"start": 1.0, "end": 2.5, "text": "Hello"},
            {"start": 3.0, "end": 4.0, "text": "world."},
        ])
        self.assertEqual(query, "Hello world.")
        self.assertEqual(model.transcribe.call_args_list[0].kwargs, {"vad_filter": True})
        self.assertEqual(model.transcribe.call_args_list[1].kwargs, {"vad_filter": False})
        module.Transcriber(device="cpu")
        load.assert_called_with("small", device="cpu", compute_type="float32",
                                local_files_only=module.HF_HUB_OFFLINE)
        ctranslate2.get_cuda_device_count = lambda: 0
        module.Transcriber()
        load.assert_called_with("small", device="cpu", compute_type="float32",
                                local_files_only=module.HF_HUB_OFFLINE)


if __name__ == "__main__":
    unittest.main()
