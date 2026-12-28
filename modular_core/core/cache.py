"""Bounded LRU of active fact pages. The owner verifies access and holds its lock."""

from collections import OrderedDict
import json


MAX_BYTES = 4 * 1024 * 1024
MAX_ENTRIES = 256


def _encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class FactCache:
    """Account for serialized key and value bytes. Never keep a reference to a caller's rows."""

    def __init__(self, capacity):
        self.capacity = capacity
        self._entries = OrderedDict()
        self._version = None
        self._used = 0
        self._hits = self._misses = self._evictions = self._invalidations = 0

    def get(self, scope, limit, version):
        if version != self._version:
            self.clear()
            self._version = version
        key = (scope, limit)
        entry = self._entries.get(key)
        if entry is None:
            self._misses += 1
            return None
        self._entries.move_to_end(key)
        self._hits += 1
        return json.loads(entry[0])

    def put(self, scope, limit, rows):
        if not rows:
            return
        key = (scope, limit)
        size = len(_encode(key))
        # Encode one bounded row at a time. Oversized pages leave existing hot pages intact.
        buf = bytearray(b"[")
        for i, row in enumerate(rows):
            if i:
                buf.extend(b",")
            part = _encode(row)
            if size + len(buf) + len(part) + 1 > self.capacity:
                return
            buf.extend(part)
        buf.extend(b"]")
        size += len(buf)
        while len(self._entries) >= MAX_ENTRIES or self._used + size > self.capacity:
            _, (_, charge) = self._entries.popitem(last=False)
            self._used -= charge
            self._evictions += 1
        self._entries[key] = (bytes(buf), size)
        self._used += size

    def invalidate(self, scope, local_version=None):
        for key in [k for k in self._entries if k[0] == scope]:
            _, charge = self._entries.pop(key)
            self._used -= charge
            self._invalidations += 1
        if local_version is not None:
            self._version = local_version

    def clear(self):
        self._invalidations += len(self._entries)
        self._entries.clear()
        self._used = 0

    def stats(self):
        return dict(
            hits=self._hits,
            misses=self._misses,
            entries=len(self._entries),
            bytes=self._used,
            capacity=self.capacity,
            evictions=self._evictions,
            invalidations=self._invalidations,
        )
