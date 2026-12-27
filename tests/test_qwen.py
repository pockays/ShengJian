import io
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from diary import read_file, transcribe
from qwen_local import LocalQwen, installation


class LocalTests(unittest.TestCase):
    def test_no_fallback(self):
        with tempfile.TemporaryDirectory() as empty:
            with (
                patch("qwen_local.MODEL", Path(empty) / "Qwen3-ASR-1.7B-hf"),
                self.assertRaisesRegex(RuntimeError, "Qwen3-ASR-1.7B-hf"),
            ):
                installation(Path(empty))

    def test_pause_detection(self):
        audio, sr = read_file("work/zh.wav")
        with patch("qwen_local.recognizer.run") as run:
            run.return_value = "第一句\n第二句"
            output = transcribe(np.concatenate([audio, np.zeros(sr), audio]), sr)
            self.assertEqual(output, "第一句\n第二句")
            _, chunks, total, _ = run.call_args.args
            self.assertEqual(total, 2)
            chunks = list(chunks)
            self.assertEqual(len(chunks), 2)
            self.assertTrue(all(x.dtype == np.float32 and len(x) > sr for x in chunks))

    def test_pipe_order_reuse_no_prompts(self):
        proc = Mock()
        proc.poll.return_value = None
        proc.stdin = io.BytesIO()
        proc.stdout = io.BytesIO(
            b"".join(
                json.dumps(x).encode() + b"\n"
                for x in [
                    {"device": "cuda:0"},
                    {"device": "cuda:0", "text": "甲"},
                    {"device": "cuda:0", "text": "乙"},
                    {"device": "cuda:0", "text": "甲"},
                ]
            )
        )
        target = LocalQwen()
        self.addCleanup(target.close)
        with (
            patch("qwen_local.installation", return_value=Path.cwd()),
            patch("qwen_local.subprocess.Popen", return_value=proc) as launch,
        ):
            one = np.ones(1600, dtype=np.float32)
            two = np.zeros(1700, dtype=np.float32)
            self.assertEqual(
                target.run(Path.cwd(), [one, two], 2, lambda s: None), "甲\n乙"
            )
            self.assertEqual(target.run(Path.cwd(), [one], 1, lambda s: None), "甲")
            launch.assert_called_once()
            self.assertEqual(
                proc.stdin.getvalue(),
                b"".join(
                    struct.pack("<I", x.nbytes) + x.tobytes() for x in (one, two, one)
                ),
            )
            self.assertFalse(hasattr(target, "cached_audio"))
            self.assertTrue(target.timer.is_alive())
            target.close()
            self.assertIsNone(target.timer)
            self.assertIsNone(target.proc)

    def test_model_failure(self):
        worker = LocalQwen()
        p = Mock()
        p.poll.return_value = None
        p.stdout = io.BytesIO(b'{"error":"failed to load"}\n')
        worker.proc = p
        with self.assertRaisesRegex(RuntimeError, "failed to load"):
            worker.run(Path.cwd(), [np.ones(2000)], 1, lambda s: None)
        self.assertIsNone(worker.proc)
        self.assertIsNone(worker.timer)


if __name__ == "__main__":
    unittest.main()
