"""Elapsed wall-clock minutes within a day or explicitly across midnight."""

import re

from ..core.exchange import Result
from ._calculation import clean

_CLOCK = r"(?:[01][0-9]|2[0-3]):[0-5][0-9]"
_MIN = r"(?:minutes?|mins?|минуты?|мин)"
_BOTH = r"(?:hours? and minutes?|часов и минут)"
_PREFIX = (
    rf"(?:(?:how many|сколько) (?P<unit>{_MIN}|{_BOTH})"
    r"(?: прошло| пройдёт| пройдет| are there| are| elapsed| pass)?|"
    r"how (?:long|much time)(?: is there)?|сколько времени(?: прошло| пройдёт| пройдет)?|"
    r"(?:elapsed )?time|duration|(?:какой )?интервал|длительность|время)"
)
_NIGHT = (
    r"(?:overnight|(?:the )?next day|(?:across|past) midnight|"
    r"на следующий день|следующего дня|(?:с переходом )?через полночь)"
)
_SPAN = (
    rf"(?:{_PREFIX} )?"
    rf"(?:(?:from|с|от) (?P<start>{_CLOCK}) (?:to|until|до) (?P<end>{_CLOCK})|"
    rf"(?:between|между) (?P<first>{_CLOCK}) (?:and|и) (?P<last>{_CLOCK}))"
    rf"(?:,? (?P<night>{_NIGHT})| \((?P<note>{_NIGHT})\))?"
    r"(?: (?:in|в) (?P<format>minutes|hours and minutes|минутах|часах и минутах))?"
)


def _minutes(token):
    return int(token[:2]) * 60 + int(token[3:])


def solve(text: str) -> Result | None:
    text = clean(text).lower()
    m = re.fullmatch(_SPAN, text)
    if not m or (m["unit"] and m["format"]):
        return None
    start = _minutes(m["start"] or m["first"])
    end = _minutes(m["end"] or m["last"])
    overnight = bool(m["night"] or m["note"])
    if start == end or overnight != (end < start):
        return None
    delta = end - start + (1440 if overnight else 0)
    hour, minute = ("ч", "мин") if re.search("[а-яё]", text) else ("h", "min")
    value = f"{delta} {minute}"
    basis = f"{end}{' + 1440' if overnight else ''} - {start} = {value}"
    if (m["unit"] or m["format"] or "").startswith(("час", "hour")):
        value = f"{delta // 60} {hour} {delta % 60} {minute}"
        basis += f" = {value}"
    return Result("calculation", "intervals", value, basis)
