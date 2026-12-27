"""Small per-conversation submission log. Never used to populate the send queue."""

import json
import os
import tempfile
import time
from pathlib import Path

import win32crypt

WEEK = 7 * 86400
LIMIT = 100


class History:
    def __init__(self, path=None):
        self.path = (
            path or Path(os.environ["LOCALAPPDATA"]) / "ShengJian" / "submitted.dat"
        )
        self.data = {}
        self.error = False
        if self.path.is_file():
            try:
                _, plain = win32crypt.CryptUnprotectData(
                    self.path.read_bytes(), None, None, None, 1
                )
                self.data = json.loads(plain)
                if self.trim():
                    self.save()
            except Exception:
                self.error = True
                self.data = {}

    def trim(self):
        cutoff = time.time() - WEEK
        kept = {}
        for key, items in self.data.items():
            items = [x for x in items if x[0] >= cutoff][-LIMIT:]
            if items:
                kept[key] = items
        changed = self.data != kept
        self.data = kept
        return changed

    def save(self):
        if self.error:
            return
        tmp = None
        try:
            self.path.parent.mkdir(exist_ok=True, parents=True)
            encrypted = win32crypt.CryptProtectData(
                json.dumps(self.data, ensure_ascii=False).encode(),
                "ShengJian",
                None,
                None,
                None,
                1,
            )
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as out:
                tmp = Path(out.name)
                out.write(encrypted)
            tmp.replace(self.path)
        except Exception:
            self.error = True
        finally:
            if tmp:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass

    def recent(self, sender, peer):
        if not sender or not peer:
            return []
        if self.trim():
            self.save()
        return self.data.get(f"{sender}/{peer}", [])

    def add(self, sender, peer, text):
        self.data.setdefault(f"{sender}/{peer}", []).append([time.time(), text])
        self.trim()
        self.save()

    def clear(self, sender, peer):
        self.data.pop(f"{sender}/{peer}", None)
        self.save()
