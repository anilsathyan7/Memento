import os
from pathlib import Path
import subprocess
import sys
import unittest


class ConfigTests(unittest.TestCase):
    def test_hugging_face_offline_default_and_override(self):
        root = Path(__file__).resolve().parents[1]
        for setting, expected in ((None, "1 True"), ("0", "0 False"), ("1", "1 True")):
            with self.subTest(setting=setting):
                env = os.environ.copy()
                env.pop("HF_HUB_OFFLINE", None)
                if setting is not None:
                    env["HF_HUB_OFFLINE"] = setting
                result = subprocess.run(
                    [sys.executable, "-c", "import os, config; print(os.environ['HF_HUB_OFFLINE'], config.HF_HUB_OFFLINE)"],
                    cwd=root, env=env, capture_output=True, text=True, check=True,
                )
                self.assertEqual(result.stdout.strip(), expected)


if __name__ == "__main__":
    unittest.main()
