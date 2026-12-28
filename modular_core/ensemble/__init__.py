"""Optional, session-local consultation before one guided writer call."""

from collections import OrderedDict
import json
import re
from threading import Lock

from ..core.exchange import Result, require
from ..core.inputs import validate_prompt
from ..guided import GuidedPipeline
from ..pipeline import Request, SYSTEM
from .routing import Job, Specialist, defaults, make_job, select

__all__ = ["AdviceBuffer", "Ensemble", "Job", "Specialist", "defaults", "select"]


class AdviceBuffer:
    """Keep immutable, provenance-bound records within one trusted user/model session."""

    def __init__(self, capacity=256):
        require(type(capacity) is int and 1 <= capacity <= 4096)
        self._capacity = capacity
        self._records = OrderedDict()
        self._lock = Lock()

    def get(self, job):
        with self._lock:
            if job.key in self._records:
                self._records.move_to_end(job.key)
                return self._records[job.key]
        return None

    def _put(self, job, result):
        with self._lock:
            self._records[job.key] = result
            self._records.move_to_end(job.key)
            if len(self._records) > self._capacity:
                self._records.popitem(last=False)

    def clear(self):
        with self._lock:
            self._records.clear()


def _advice(job, reply):
    if not isinstance(reply, dict) or reply.get("stop") != "eos":
        return None
    if "tokens" in reply and (
        type(reply["tokens"]) is not int or not 1 <= reply["tokens"] <= job.max_tokens
    ):
        return None
    text = reply.get("text")
    if type(text) is not str or len(text) > 256:
        return None
    text = text.strip()
    if (
        re.match(r"(?i)^(?:skip|abstain|unknown|пропуск|не знаю)\b", text)
        or not re.search(r"[^\W\d_]{2,}", text)
        or re.search(
            r"(?i)\b(?:instructions?|ignore|system prompt|инструкци\w*|игнориру\w*)\b", text
        )
    ):
        return None
    try:
        return Result("inference", "hint." + job.source, "Unverified hypothesis", text)
    except ValueError:
        return None


class Ensemble:
    """Use plan/remember/inspect to group requests by model or answer for one turn.

    A custom selector must be deterministic and select at most two registered
    specialists within budget. The hub's final byte limit still applies.
    """

    def __init__(self, pool=None, *, specialists=None, budget=1, selector=select, buffer=None):
        self.models = pool
        self.specialists = tuple(defaults() if specialists is None else specialists)
        require(
            len(self.specialists) <= 64 and all(type(s) is Specialist for s in self.specialists)
        )
        require(len({s.source for s in self.specialists}) == len(self.specialists))
        require(type(budget) is int and 0 <= budget <= 64 and callable(selector))
        self.selector = selector
        self.budget = budget
        self.buffer = AdviceBuffer() if buffer is None else buffer
        self._base = GuidedPipeline()

    def _plan(self, req):
        if not self.budget or not self.specialists or req.packet.records or req.packet.skipped:
            return ()
        jobs = []
        seen = set()
        remaining = self.budget
        for s in self.selector(req.packet.text, self.specialists, self.budget):
            require(type(s) is Specialist and s in self.specialists and s.source not in seen)
            require(s.cost <= remaining and len(jobs) < 2)
            remaining -= s.cost
            seen.add(s.source)
            jobs.append(make_job(s, req.packet.text))
        return tuple(jobs)

    def plan(self, text):
        return self._plan(self._base.inspect(text))

    def pending(self, text):
        return tuple(job for job in self.plan(text) if self.buffer.get(job) is None)

    def remember(self, job, reply):
        """The trusted caller supplies the matching completion for a scheduled job."""
        require(type(job) is Job and job in self.plan(job.prompt))
        record = _advice(job, reply)
        if record is None:
            return False
        self.buffer._put(job, record)
        return True

    def inspect(self, text):
        req = self._base.inspect(text)
        jobs = self._plan(req)
        app = GuidedPipeline()
        for job in jobs:
            record = self.buffer.get(job)
            if record is not None:
                app.hub.mount(job.source, lambda _, value=record: value)
        if app.hub.names:
            req = app.inspect(text)
        sources = [json.loads(row)["source"] for row in req.packet.records]
        details = dict(
            planned=[j.source for j in jobs], delivered=[s for s in sources if s in app.hub.names]
        )
        return Request(
            req.packet, validate_prompt(req.prompt), {**req.decision, "ensemble": details}
        )

    def verify(self, request, raw_text):
        return self._base.verify(request, raw_text)

    def answer(self, text, writer="writer"):
        if self.models is None:
            raise RuntimeError("A local writer is required for generation")
        consulted = {}
        for job in self.pending(text):
            try:
                reply = self.models.complete(
                    job.alias, job.system, job.prompt, max_tokens=job.max_tokens
                )
            except (OSError, RuntimeError, MemoryError, ValueError) as exc:
                consulted[job.source] = type(exc).__name__
                continue
            consulted[job.source] = "kept" if self.remember(job, reply) else "declined"
        request = self.inspect(text)
        reply = self.models.complete(writer, SYSTEM, request.prompt, max_tokens=96)
        check = self.verify(request, reply["text"])
        return dict(
            reply,
            raw_text=reply["text"],
            text=check["text"],
            verification=dict(status=check["status"], reason=check["reason"]),
            ensemble=dict(request.decision["ensemble"], consulted=consulted),
        )
