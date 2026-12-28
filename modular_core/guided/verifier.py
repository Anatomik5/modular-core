"""Check a single stated result against a delivered, reproducible calculation."""

from fractions import Fraction
import re

from ..core.exchange import dump
from ..experts import units
from ..pipeline import Request
from .arguments import ArgumentExtractor, SOLVERS
from .router import SemanticRouter

_NUM = re.compile(
    r"(?<![\w:.,])([+-]?[0-9]{1,45}(?:[.,][0-9]{1,45}|/[0-9]{1,45})?)"
    r"(?![0-9]|[.,:][0-9])\s*(%|[a-zа-яё]+)?",
    re.I,
)
_FINAL = re.compile(
    r"(?:=|(?:\b(?:answer|ответ|итого|результат|therefore|thus|значит|итак|"
    r"получается|следовательно)\b)[: ,]*)",
    re.I,
)
_UNCLEAR = re.compile(
    r"\b(?:не|нет|not|no|cannot|can['’]t|wrong|incorrect|ни|ошиб\w*|неверн\w*|"
    r"unknown|insufficient|недостаточно|неизвест\w*|or|или|thousand\w*|million\w*|"
    r"billion\w*|тысяч\w*|тыс|млн|млрд|миллион\w*|миллиард\w*)\b|"
    r"[1-9]\d*,\d{3}(?!\d)|\d[eE][-+]?\d",
    re.I,
)
_TIME = {"s": Fraction(1, 60), "min": 1, "h": 60}


def _claim(segment, key):
    """One quantity or a duration in multiple units. Ignore ambiguity."""
    matches = list(_NUM.finditer(segment))
    if not matches or re.search(r"\d", _NUM.sub("", segment)):
        return None
    if re.search(r"[*/^×÷=]", _NUM.sub("#", segment)):
        return None
    amounts = []
    for match in matches:
        raw, tag = match.groups()
        value = Fraction(raw.replace(",", "."))
        tag = tag or ""
        symbol = (
            "%" if re.fullmatch(r"%|percent|процент(?:а|ов)?", tag, re.I) else units._lookup(tag)
        )
        amounts.append((value, symbol))
    if key == "intervals" and all(unit in _TIME for _, unit in amounts):
        for i in range(1, len(matches)):
            gap = segment[matches[i - 1].end() : matches[i].start()].strip()
            if gap not in ("", ",", "and", "и") or _TIME[amounts[i - 1][1]] <= _TIME[amounts[i][1]]:
                return None
        return sum(v * _TIME[u] for v, u in amounts), "min"
    if len(amounts) == 1:
        return amounts[0]
    return None


def _result(text, key):
    # Only accept a clear standalone claim, conclusion, or leading answer.
    text = text.replace("−", "-").replace("**", "").replace(r"\%", "%").strip()
    if _UNCLEAR.search(text):
        return None
    try:
        final = _FINAL.split(text)
        if len(final) > 1 and (claim := _claim(final[-1], key)):
            return claim
        if claim := _claim(text, key):
            return claim
        first, *rest = re.split(r"[.!;]\s+|\n|\s+(?:because|since|так как|поскольку)\s+", text)
        if rest and not re.search(r"[=×*/]", first):
            return _claim(first, key)
    except (ValueError, ZeroDivisionError):
        pass
    return None


def _evidence(request):
    packet = request.packet
    if len(packet.records) != 1 or packet.skipped or packet.prompt() != request.prompt:
        return None
    key = SemanticRouter().route(packet.text)
    if not key or not (args := ArgumentExtractor().extract(packet.text, key)):
        return None
    result = SOLVERS[key](args)
    if result and packet.records[0] == dump(dict(source=key, **result.fields())):
        return result
    return None


class AnswerVerifier:
    """A targeted consistency check, not a proof of the writer's explanation."""

    def verify(self, request: Request, raw_text: str) -> dict:
        if not isinstance(raw_text, str):
            raise ValueError("Expected a text answer")
        record = _evidence(request)
        if not record:
            return dict(text=raw_text, status="abstain", reason="no_single_checked_record")
        expected = _claim(record.value, record.key)
        claim = _result(raw_text, record.key) if len(raw_text) <= 4096 else None
        if claim is None or expected is None:
            return dict(text=raw_text, status="uncertain", reason="ambiguous_claim")
        value, unit = claim
        if expected[1] and unit is None:
            return dict(text=raw_text, status="uncertain", reason="missing_unit")
        if claim == expected:
            return dict(text=raw_text, status="supported", reason="result_matches")
        if record.key == "units" and unit in units._SYMBOLS and "=" in raw_text:
            dimension, scale = units._SYMBOLS[unit]
            target, factor = units._SYMBOLS[expected[1]]
            if dimension == target and value * scale == expected[0] * factor:
                return dict(text=raw_text, status="uncertain", reason="equivalent_unit")
        prefix = "Расчёт" if re.search("[а-яё]", request.packet.text, re.I) else "Calculation"
        return dict(
            text=f"{prefix}: {record.basis}.",
            status="corrected",
            reason="unit_mismatch" if unit != expected[1] else "number_mismatch",
        )
