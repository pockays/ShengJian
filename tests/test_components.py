import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch

import components as c
from diary import ROOT


class ComponentsTests(unittest.TestCase):
    def test_paths_follow_executable(self):
        self.assertEqual(c.DATA, ROOT / "components")
        for path in (c.MODEL, c.TORCH, c.NODE, c.SERVICE):
            self.assertTrue(path.is_relative_to(c.DATA))

    def test_cancel_and_resume(self):
        cancel = Event()
        first = io.BytesIO(b"abc")
        first.status = 200
        first.headers = {"Content-Length": "6"}
        last = io.BytesIO(b"def")
        last.status = 206
        last.headers = {"Content-Length": "3", "Content-Range": "bytes 3-5/6"}
        url = first.url = last.url = "https://example.invalid/model"
        checksum = hashlib.sha256(b"abcdef").hexdigest()

        def progress(text):
            if "MB" in text:
                cancel.set()

        with tempfile.TemporaryDirectory() as td, patch(
            "components.urllib.request.urlopen", side_effect=[first, last]
        ) as fetch:
            dest = Path(td) / "model"
            with self.assertRaises(c.Cancelled):
                c.download(dest, url, checksum, progress, cancel)
            self.assertFalse(dest.exists())
            self.assertEqual(dest.with_suffix(".part").read_bytes(), b"abc")
            cancel.clear()
            c.download(dest, url, checksum, lambda text: None, cancel)
            self.assertEqual(fetch.call_args.args[0].get_header("Range"), "bytes=3-")
            self.assertEqual(dest.read_bytes(), b"abcdef")
            self.assertFalse(dest.with_suffix(".part").exists())

    def test_cancel_before_setup(self):
        cancel = Event()
        cancel.set()
        with patch("components.urllib.request.urlopen") as fetch:
            with self.assertRaises(c.Cancelled):
                c.install_asr(False, lambda text: None, cancel)
            with self.assertRaises(c.Cancelled):
                c.install_qq("1234567", {}, 23866, lambda text: None, cancel)
            fetch.assert_not_called()
