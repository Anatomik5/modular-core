"""One-shot, addressed vector attachments for request ports.

Only the original request is published. IDs belong to one MemoryBus journal.
The two endpoints share volatile delivery receipts, bounded by that journal
(4096 messages). A receipt retains the original text because readers can
only see the newest 1024 requests. Receipts and vectors do not survive restart.

cache_bytes bounds packed float64 payloads per channel, not Python overhead.
At most 256 pairs of space identifiers are retained. As for the bus itself,
use trusted in-process modules and separate scopes for confidential plaintext.
"""

from collections import OrderedDict
from math import isfinite
import re
import struct
from threading import Lock
from uuid import uuid4

from modular_core.core.memory import MemoryBus


_SPACE = re.compile("[0-9a-f]{64}")
_MAX_BYTES = 4 * 1024 * 1024
_MAX_DIM = 4096
_PAGE = 1024
_CONNECT = Lock()


def _spaces(source, target):
    for space in (source, target):
        if type(space) is not str or not _SPACE.fullmatch(space):
            raise ValueError("Expected a lowercase space fingerprint")


def _pack(values):
    if values is None:
        return None
    if type(values) not in (tuple, list) or not 1 <= len(values) <= _MAX_DIM:
        raise ValueError("Expected 1 to 4096 floats")
    snapshot = tuple(values)
    if not 1 <= len(snapshot) <= _MAX_DIM or not all(
        type(v) is float and isfinite(v) for v in snapshot
    ):
        raise ValueError("Expected finite floats")
    return struct.pack(f"<{len(snapshot)}d", *snapshot)


class _Delivery:
    def __init__(self, scope, writer, capacity):
        self.scope = scope
        self.writer = writer
        self.capacity = capacity
        self.lock = Lock()
        self.pending = {}
        self.vectors = OrderedDict()
        self.used = 0
        self.evictions = 0
        self.last_id = 0

    def attach(self, key, source, target, payload):
        if payload is None or len(payload) > self.capacity:
            return
        while len(self.vectors) >= 256 or self.used + len(payload) > self.capacity:
            _, (_, _, old) = self.vectors.popitem(last=False)
            self.used -= len(old)
            self.evictions += 1
        self.vectors[key] = source, target, payload
        self.used += len(payload)


class _Sender:
    __slots__ = ("__port", "__delivery")

    def __init__(self, port, delivery):
        self.__port = port
        self.__delivery = delivery

    def send(self, text, source, target, values):
        _spaces(source, target)
        payload = _pack(values)
        d = self.__delivery
        with d.lock:
            if len(d.pending) >= 4096:
                raise RuntimeError("Too many pending messages")
            row = self.__port.publish(d.scope, text, kind="request")
            key = row["id"]
            if row["source"] != d.writer or key <= d.last_id:
                raise ValueError("Invalid request receipt")
            d.last_id = key
            d.pending[key] = row["text"]
            d.attach(key, source, target, payload)
            return key

    def clear(self):
        """Drop every attachment without revoking undelivered text."""
        d = self.__delivery
        with d.lock:
            d.vectors.clear()
            d.used = 0

    def stats(self):
        d = self.__delivery
        with d.lock:
            return dict(
                pending=len(d.pending),
                entries=len(d.vectors),
                bytes=d.used,
                capacity=d.capacity,
                evictions=d.evictions,
            )


class _Receiver:
    __slots__ = ("__port", "__delivery")

    def __init__(self, port, delivery):
        self.__port = port
        self.__delivery = delivery

    def _verified(self, key, text):
        """Check the bound author and exact record. Fail closed on mutations."""
        d = self.__delivery
        rows = self.__port.read(d.scope, kind="request", limit=1)
        if rows and rows[-1]["id"] > key:
            rows = self.__port.read(d.scope, kind="request", limit=_PAGE)
            if len(rows) == _PAGE and rows[0]["id"] > key:
                return False  # Outside the readable window. Only text is safe.
        for row in rows:
            if (
                row["id"] == key
                and row["source"] == d.writer
                and row["text"] == text
                and not row["tags"]
                and row["replaces"] is None
            ):
                return True
        raise PermissionError("Request unavailable")

    def take(self, id, source, target, dim):
        """Consume once, also on a valid but incompatible space or dimension."""
        if type(id) is not int or not 1 <= id < 2**63:
            raise ValueError("Invalid request ID")
        _spaces(source, target)
        if type(dim) is not int or not 1 <= dim <= _MAX_DIM:
            raise ValueError("Invalid vector dimension")
        d = self.__delivery
        with d.lock:
            if id not in d.pending:
                raise PermissionError("Request unavailable")
            text = d.pending[id]
            verified = self._verified(id, text)
            del d.pending[id]
            vector = d.vectors.pop(id, None)
            if vector is None:
                return text, None
            origin, address, payload = vector
            d.used -= len(payload)
            if not verified or (origin, address, len(payload)) != (source, target, dim * 8):
                return text, None
            return text, struct.unpack(f"<{dim}d", payload)


def exchange(bus, scope, *, cache_bytes=262144):
    """Connect a fresh writer/reader pair. Use cache_bytes=0 for text only."""
    if not isinstance(bus, MemoryBus):
        raise ValueError("Expected a MemoryBus")
    if type(cache_bytes) is not int or not 0 <= cache_bytes <= _MAX_BYTES:
        raise ValueError("Invalid vector cache capacity")
    name = "vector." + uuid4().hex
    with _CONNECT:
        if bus.stats()["modules"] > 254:
            raise ValueError("Two free bus connections required")
        writer = bus.connect(name + ".tx", write=[scope])
        reader = bus.connect(name + ".rx", read=[scope])
    delivery = _Delivery(scope, name + ".tx", cache_bytes)
    return _Sender(writer, delivery), _Receiver(reader, delivery)
