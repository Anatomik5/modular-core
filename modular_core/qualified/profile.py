"""Admission from paired qualification outcomes, never from user requests."""

from dataclasses import dataclass, field, InitVar
import hashlib
import math
from pathlib import Path
import re

SCHEMA = "qualified/v1"
_SPLIT = re.compile(r"(.+)-(\d{5})-of-(\d{5})\.gguf", re.I)


def _alias(name):
    if type(name) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", name):
        raise ValueError("Invalid model or domain name")
    return name


def _mib(value):
    if type(value) not in (int, float) or not 0 < value < math.inf:
        raise ValueError("Expected a finite positive MiB measurement")
    return value


def _grades(values):
    if (
        type(values) not in (tuple, list)
        or len(values) != 8
        or any(type(v) is not int or v not in (0, 1) for v in values)
    ):
        raise ValueError("Expected eight ordered binary grades per alias")
    return tuple(values)


def _hashes(values):
    if type(values) is str:
        values = [values]
    if (
        type(values) not in (tuple, list)
        or not 1 <= len(values) <= 99999
        or any(type(v) is not str or not re.fullmatch("[a-fA-F0-9]{64}", v) for v in values)
    ):
        raise ValueError("Expected SHA-256 hex digests in GGUF shard order")
    return tuple(v.lower() for v in values)


def _parts(path, count):
    path = Path(path)
    match = _SPLIT.fullmatch(path.name)
    if not match and count == 1:
        return (path,)
    if not match or int(match[2]) != 1 or int(match[3]) != count:
        raise ValueError("Expected the first GGUF shard and a digest for every shard")
    return tuple(
        path.with_name(f"{match[1]}-{i:05d}-of-{count:05d}{path.suffix}")
        for i in range(1, count + 1)
    )


@dataclass(frozen=True, slots=True)
class _Entry:
    alias: str
    peak: float
    hashes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _Series:
    domain: str
    grades: tuple[tuple[str, tuple[int, ...]], ...]


@dataclass(frozen=True, slots=True)
class Profile:
    """Use qualify() or from_dict(). Peak RSS is an eligibility estimate, not an OS cap."""

    base: str
    peaks: InitVar[dict]
    scores: InitVar[dict]
    budget_mib: float
    hashes: InitVar[dict | None] = None
    _entries: tuple[_Entry, ...] = field(init=False)
    _series: tuple[_Series, ...] = field(init=False)

    def __post_init__(self, peaks, scores, hashes):
        entries, series = _validate(self.base, peaks, scores, self.budget_mib, hashes)
        object.__setattr__(self, "_entries", entries)
        object.__setattr__(self, "_series", series)

    @property
    def winners(self):
        peaks = {e.alias: e.peak for e in self._entries}
        result = {}
        for series in self._series:
            base = dict(series.grades)[self.base]
            candidates = []
            for name, grades in series.grades:
                correct = sum(grades)
                losses = sum(b > a for a, b in zip(grades, base))
                if (
                    correct >= 5
                    and correct >= sum(base) + 2
                    and losses <= 1
                    and peaks[name] <= self.budget_mib
                ):
                    candidates.append((-correct, losses, peaks[name], name))
            if candidates:
                result[series.domain] = min(candidates)[-1]
        return result

    @property
    def pinned(self):
        return bool(self._entries[0].hashes)

    def to_dict(self):
        """Export only grades and model metadata, without any prompts or file paths."""
        return dict(
            schema=SCHEMA,
            base=self.base,
            budget_mib=self.budget_mib,
            peaks={e.alias: e.peak for e in self._entries},
            hashes={e.alias: list(e.hashes) for e in self._entries} if self.pinned else None,
            scores={s.domain: {a: list(g) for a, g in s.grades} for s in self._series},
        )

    @classmethod
    def from_dict(cls, doc):
        if (
            type(doc) is not dict
            or set(doc) != {"schema", "base", "budget_mib", "peaks", "hashes", "scores"}
            or doc["schema"] != SCHEMA
        ):
            raise ValueError("Unsupported qualification profile")
        return qualify(**{k: v for k, v in doc.items() if k != "schema"})

    def verify_files(self, paths, alias=None):
        """Check selected aliases, or the base and all winners if no alias is specified."""
        if not self.pinned:
            raise ValueError("Profile has no weight digests")
        names = {alias} if alias is not None else {self.base, *self.winners.values()}
        for name in sorted(names):
            self._verify(paths, name, {})

    def _verify(self, paths, name, cache):
        """Reuse a verification while the trusted local paths and file metadata are unchanged."""
        expected = next((e.hashes for e in self._entries if e.alias == name), None)
        if not expected or name not in paths:
            raise ValueError(f"Missing file or weight digest for {name}")
        parts = _parts(paths[name], len(expected))

        def identity():
            result = []
            for path in parts:
                st = path.stat()
                result.append(
                    (path.resolve(), st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
                )
            return tuple(result)

        stamp = identity()
        if cache.get(name) == (expected, stamp):
            return
        for path, sha in zip(parts, expected):
            with path.open("rb") as handle:
                if hashlib.file_digest(handle, "sha256").hexdigest() != sha:
                    raise ValueError(f"Weight digest mismatch for {name}")
        if identity() != stamp:
            raise ValueError(f"Weights changed during verification for {name}")
        cache[name] = (expected, stamp)


def _validate(base, peaks, scores, budget_mib, hashes):
    _alias(base)
    _mib(budget_mib)
    if type(peaks) is not dict or base not in peaks or _mib(peaks[base]) > budget_mib:
        raise ValueError("A base model within the memory budget is required")
    if hashes is not None and (type(hashes) is not dict or hashes.keys() != peaks.keys()):
        raise ValueError("Pin every measured alias or omit hashes")
    if type(scores) is not dict or not scores:
        raise ValueError("Expected at least one qualification series")
    entries = []
    for name, peak in peaks.items():
        digests = () if hashes is None else _hashes(hashes[name])
        entries.append(_Entry(_alias(name), _mib(peak), digests))
    series = []
    for domain, results in scores.items():
        if type(results) is not dict or base not in results or not results.keys() <= peaks.keys():
            raise ValueError("Each series requires base grades and measured aliases")
        series.append(
            _Series(_alias(domain), tuple((a, _grades(g)) for a, g in sorted(results.items())))
        )
    return tuple(sorted(entries, key=lambda x: x.alias)), tuple(
        sorted(series, key=lambda x: x.domain)
    )


def qualify(base, peaks, scores, budget_mib, *, hashes=None):
    """Each domain maps aliases, including the base, to grades in the same case order."""
    return Profile(base, peaks, scores, budget_mib, hashes)
