"""One per-source result format and one consumer boundary. No model catalogue."""

from collections.abc import Mapping
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
import json, re, unicodedata
from modular_core.core.memory import MemoryBus
from modular_core.core.channel import exchange
from modular_core.core.space import Space
from modular_core.core.inputs import _restricted

protocol = "expert-result/v1"
IDENT = re.compile("[a-z][a-z0-9_.-]{0,30}")


def require(ok):
    if not ok:
        raise ValueError("Invalid expert record or input")


def plain(x, limit):
    require(
        type(x) is str
        and x.strip()
        and len(x.encode()) <= limit
        and "<|" not in x
        and all(not unicodedata.category(c).startswith("C") and c not in "\u2028\u2029" for c in x)
    )
    return x


def question(q):
    plain(q, 200)
    require(not q.lstrip().startswith("/") and not _restricted(q))
    return q


def dump(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False)


def digest(s):
    return sha256(s.encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class Vector:
    space: Space
    values: tuple

    def __post_init__(self):
        require(
            type(self.space) is Space
            and type(self.values) is tuple
            and len(self.values) == self.space.dim
            and all(type(x) is float and isfinite(x) and abs(x) <= 1e8 for x in self.values)
        )


@dataclass(frozen=True, slots=True)
class Result:
    kind: str
    key: str
    value: str
    basis: str
    confidence: float | None = None
    vector: Vector | None = None

    def __post_init__(self):
        require(self.kind in ("fact", "calculation", "inference", "observation"))
        require(type(self.key) is str and IDENT.fullmatch(self.key))
        plain(self.value, 100)
        plain(self.basis, 200)
        require(
            self.confidence is None
            or (type(self.confidence) in (float, int) and 0 <= self.confidence <= 1)
        )
        require(self.vector is None or type(self.vector) is Vector)

    def fields(self):
        return dict(
            kind=self.kind,
            key=self.key,
            value=self.value,
            basis=self.basis,
            confidence=self.confidence,
        )

    @classmethod
    def from_dict(cls, doc):
        # The trusted host owns sender identity. A plug-in may not set it.
        require(
            type(doc) is dict
            and set(doc) == {"schema", "kind", "key", "value", "basis", "confidence"}
            and doc["schema"] == protocol
        )
        return cls(**{k: v for k, v in doc.items() if k != "schema"})


@dataclass(frozen=True, slots=True)
class Packet:
    text: str
    records: tuple
    skipped: tuple
    attachments: tuple = ()

    def prompt(self):
        if not self.records:
            return self.text
        return self.text + "\nTool records (JSON)\n[" + ",".join(self.records) + "]"

    def fingerprint(self):
        return digest(self.prompt())

    def vectors(self, accepted):
        # No projection on shape alone. Attachments never enter a text prompt.
        return {n: v for n, v in self.attachments if v.space in accepted}

    async def send(self, consumer):
        return await consumer.reply(self.prompt())


class Hub:
    """A trusted host installs callables; untrusted plug-in code is out of scope."""

    def __init__(self):
        self._experts = {}

    @property
    def names(self):
        return tuple(self._experts)

    def mount(self, name, provider):
        require(
            type(name) is str
            and IDENT.fullmatch(name)
            and name not in self._experts
            and callable(provider)
            and len(self._experts) < 12
        )
        self._experts[name] = provider

    def remove(self, name):
        self._experts.pop(name, None)

    def extend(self, other):
        """Copy registrations, rejecting duplicates before touching the destination."""
        require(
            isinstance(other, Hub)
            and len(self.names) + len(other.names) <= 12
            and not set(self.names).intersection(other.names)
        )
        self._experts.update(other._experts)

    def prepare(self, q, *, reserve=0, source_costs=None):
        """Reserve fixed bytes plus each delivered source's extra UTF-8 bytes."""
        q = question(q)
        require(type(reserve) is int and 0 <= reserve <= 1100 - len(q.encode()))
        require(source_costs is None or isinstance(source_costs, Mapping))
        costs = {} if source_costs is None else dict(source_costs)
        for name, cost in costs.items():
            require(name in self._experts and type(cost) is int and 0 <= cost <= 1100)
        budget = 1100 - reserve
        found = []
        skipped = []
        received = {}
        with closing(MemoryBus()) as bus:
            bus.connect("operator", write=["input"]).publish("input", q, kind="request")
            reader = bus.connect("composer", read=["results"])
            for name, fn in tuple(self._experts.items()):
                port = bus.connect("expert." + name, read=["input"], write=["results"])
                try:
                    row = port.read("input", kind="request", limit=1)[0]
                    item = fn(row["text"])
                    if item is None:
                        continue
                    if type(item) is dict:
                        item = Result.from_dict(item)
                    require(type(item) is Result)
                    body = dict(schema=protocol, **item.fields())
                    if item.vector:
                        vec = item.vector
                        tx, rx = exchange(bus, "attachment")
                        target = digest("attachment/" + name + "/" + vec.space.key)
                        k = tx.send("attachment", vec.space.key, target, vec.values)
                        _, values = rx.take(k, vec.space.key, target, vec.space.dim)
                        if values is not None:
                            received[name] = Vector(vec.space, values)
                    port.publish("results", dump(body), tags=[item.kind])
                except Exception:
                    skipped.append((name, "error"))
            for row in reader.read("results"):
                name = row["source"].removeprefix("expert.")
                item = Result.from_dict(json.loads(row["text"]))
                found.append((name, item))
        values = {}
        for n, r in found:
            values.setdefault(r.key, set()).add(r.value)
        records = []
        attached = []
        for name, r in found:
            if len(values[r.key]) != 1:
                skipped.append((name, "conflict"))
                continue
            line = dump(dict(source=name, **r.fields()))
            cost = costs.get(name, 0)
            candidate = Packet(q, (*records, line), ())
            if len(candidate.prompt().encode()) + cost > budget:
                skipped.append((name, "budget"))
                continue
            budget -= cost
            records.append(line)
            if name in received:
                attached.append((name, received[name]))
        return Packet(q, tuple(records), tuple(skipped), tuple(attached))
