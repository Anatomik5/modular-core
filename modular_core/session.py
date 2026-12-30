"""Wrap a model pool with a time budget, cancellation and a journal of finished replies."""

import hashlib
import json
from pathlib import Path
import threading
import time


class Cancelled(Exception):
    """The caller no longer needs the answer."""


class Journal:
    """Append-only JSONL. Holds model replies as plain text, questions only as hashes."""

    def __init__(self, path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._rows = {}
        self._torn = False
        if self.path.exists():
            text = self.path.read_text("utf-8")
            self._torn = bool(text) and not text.endswith("\n")
            for line in text.splitlines():
                try:
                    row = json.loads(line)
                    self._rows[row["key"]] = row["reply"]
                except (ValueError, KeyError, TypeError):
                    continue  # A line cut short by a crash.

    def get(self, key):
        return self._rows.get(key)

    def put(self, key, reply):
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as file:
                line = json.dumps({"key": key, "reply": reply}, ensure_ascii=False) + "\n"
                file.write("\n" + line if self._torn else line)
            self._torn = False
            self._rows[key] = reply


class Session:
    """One question. Has the same `complete` as the pool it wraps."""

    def __init__(self, models, *, journal=None, minutes=0):
        self._models, self._journal = models, journal
        self._deadline = time.monotonic() + minutes * 60 if minutes else None
        self._cancelled = threading.Event()

    def cancel(self):
        self._cancelled.set()
        self._models.cancel()

    def complete(self, alias, system, prompt, max_tokens, **options):
        key = None
        if self._journal:
            identity = self._models.identity(alias)
            parts = [identity, system, prompt, max_tokens, sorted(options.items())]
            key = hashlib.sha256(json.dumps(parts).encode()).hexdigest()
            if reply := self._journal.get(key):
                return reply
        if self._cancelled.is_set():
            raise Cancelled
        if self._deadline is not None:
            left = self._deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("The time budget is spent")
            options["timeout"] = left
        try:
            reply = self._models.complete(alias, system, prompt, max_tokens, **options)
        except (OSError, RuntimeError):
            if self._cancelled.is_set():
                raise Cancelled from None
            raise
        if key:
            self._journal.put(key, reply)
        return reply
