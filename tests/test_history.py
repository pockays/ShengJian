import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from history import WEEK, History


class HistoryTests(unittest.TestCase):
    def test_isolation_protection_and_expiry(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "h.dat"
            h = History(p)
            h.add("10001", "10002", "sensitive text")
            self.assertFalse(h.error)
            self.assertNotIn(b"sensitive text", p.read_bytes())
            loaded = History(p)
            self.assertEqual(loaded.recent("10001", "10002")[0][1], "sensitive text")
            self.assertFalse(loaded.recent("10002", "10001"))
            with patch("history.time.time", return_value=time.time() + WEEK + 2):
                self.assertFalse(loaded.recent("10001", "10002"))
            self.assertFalse(History(p).data)

    def test_limit_and_clear(self):
        with tempfile.TemporaryDirectory() as folder:
            h = History(Path(folder) / "h.dat")
            h.data["a/b"] = [[time.time(), str(i)] for i in range(100)]
            h.add("a", "b", "next")
            h.add("a", "c", "other")
            self.assertEqual(len(h.recent("a", "b")), 100)
            self.assertEqual(h.recent("a", "b")[0][1], "1")
            h.clear("a", "b")
            self.assertFalse(h.recent("a", "b"))
            self.assertEqual(h.recent("a", "c")[0][1], "other")
