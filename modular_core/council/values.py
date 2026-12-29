"""Reduce free-form replies to one comparable value."""

from fractions import Fraction
import re

_MARK = re.compile(r"(?:ANSWER|ОТВЕТ)\s*[*_`]*\s*[:=：]\s*(.+)", re.I)
_NUMBER = re.compile(r"[+-]?\d+(?:\.\d+)?(?:/\d+)?")
_UNIT = re.compile(r"(?:\s*[^\W\d_]+\.?|\s*[%°$€₽])?")


def final(text):
    """Return the last marked answer or a bare one-line reply. Never guess from prose."""
    found = _MARK.findall(text)
    if found:
        return canon(found[-1])
    text = text.strip()
    return canon(text) if len(text) <= 32 and len(text.split()) <= 2 else None


def canon(value):
    """Exact number as a reduced fraction string, otherwise lowercase text."""
    text = str(value).strip()
    if boxed := re.search(r"\\boxed\{([^{}]*)\}", text):
        text = boxed[1]
    text = re.sub(r"\\frac\{(\d+)\}\{(\d+)\}", r"\1/\2", text)
    text = re.sub(r"[*_`$\\]", "", text) if not re.fullmatch(r"\W+", text) else text
    text = text.strip().strip("\"'«»“”").strip()
    text = re.sub(r"[.;,\s]+$", "", text).replace("−", "-")
    plain = re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))", "", text)
    plain = re.sub(r"(?<=\d),(?=\d{3}(?:,|\.|$|\s))", "", plain)  # 12,500
    plain = re.sub(r"(?<=\d),(?=\d)", ".", plain)  # 7,5
    plain = re.sub(r"\s*/\s*", "/", plain)
    match = _NUMBER.match(plain)
    if match and _UNIT.fullmatch(plain, match.end()):
        try:
            return str(Fraction(match[0]))
        except (ValueError, ZeroDivisionError):
            pass
    return re.sub(r"\s+", " ", text).lower().replace("ё", "е").strip("\"'«»“” ") or None


def same(a, b):
    """Equal text or numbers. Rounded decimals match within one part in a million."""
    if a == b:
        return a is not None
    try:
        x, y = Fraction(a), Fraction(b)
    except (TypeError, ValueError, ZeroDivisionError):
        return False
    return abs(x - y) <= max(abs(x), abs(y)) / 10**6
