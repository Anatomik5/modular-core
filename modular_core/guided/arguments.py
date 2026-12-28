"""Bind quantities to explicit roles, then delegate to the original exact solvers."""

import re

from ..experts import intervals, percentages, units
from ..experts._calculation import NUMBER, clean, number
from .router import _BLOCK

SOLVERS = {"units": units.solve, "percentages": percentages.solve, "intervals": intervals.solve}
_NUM = re.compile(rf"(?<![\w.,:]){NUMBER}(?![0-9]|[.,:][0-9])")
_WORD = re.compile("[а-яёa-z]+", re.I)
_RU = re.compile("[а-яё]", re.I)


def _numbers(text, count):
    matches = list(_NUM.finditer(text))
    if len(matches) == count and not re.search(r"\d", _NUM.sub("", text)):
        return matches
    return []


def _units(text):
    nums = _numbers(text, 1)
    if not nums or re.search(
        r"\b(?:per|each|every|both|twice|double|half|square\w*|cubic|speed|area|"
        r"по \d+|обоих|двух|вместе|половин\w*|кажд\w*|квадрат\w*|кубич\w*|"
        r"площад\w*|скорост\w*)\b",
        text,
        re.I,
    ):
        return None
    n = nums[0]
    source = _WORD.match(text, n.end() + int(text[n.end() :].startswith(" ")))
    if not source or not (src := units._lookup(source.group())):
        return None
    targets = []
    for token in _WORD.finditer(text):
        if token.start() == source.start():
            continue
        name = token.group()
        # Russian "с" before a quantity usually means "from".
        if name == "с" and token.end() < n.start():
            continue
        if symbol := units._lookup(name):
            targets.append((token.start(), symbol))
    if len(targets) != 1:
        return None
    idx, dst = targets[0]
    if src == dst or units._SYMBOLS[src][0] != units._SYMBOLS[dst][0]:
        return None
    if not re.search(
        r"\b(?:in|into|as|to|how many|how much|express\w*|convert\w*|"
        r"в|во|сколько|перев\w*|выраз\w*|пересчит\w*)\s+(?:\w+\s+)?$",
        text[:idx],
        re.I,
    ) and not re.search(r"\bсколько в $", text[: n.start()], re.I):
        return None
    return f"{n.group().replace(',', '.')} {src} in {dst}"


_CLOCK = re.compile(r"(?<![\w:])([01]?\d|2[0-3]):([0-5]\d) *(am|pm)?(?![\w:])", re.I)
_NIGHT = re.compile(
    r"\b(?:overnight|next (?:day|morning)|tomorrow|(?:across|past|after) midnight|"
    r"на следующий день|следующ(?:его|им) (?:дня|утр\w*)|завтра|через полночь|после полуночи)\b"
)
_DURATION = re.compile(
    r"\b(?:how (?:long|much time)|elapsed|duration|lasted|interval|minutes?|mins?|"
    r"сколько (?:времени|часов)|минут\w*|мин|длительност\w*|длил\w*|прошл\w*|продолж\w*|"
    r"интервал\w*)\b"
)


def _intervals(text):
    text = text.lower()
    clocks = list(_CLOCK.finditer(text))
    if len(clocks) != 2 or re.search(r"\d", _CLOCK.sub("", text)) or not _DURATION.search(text):
        return None
    if re.search(
        r"\b(?:except|break\w*|pause\w*|stopover|excluding|earlier|later|seconds?|secs?|"
        r"subtract\w*|lunch|выч(?:ти|есть)|обед\w*|исключ\w*|"
        r"time zones?|utc|gmt|перерыв\w*|пауз\w*|вычет\w*|раньше|позже|опозд\w*|"
        r"секунд\w*|сек|пояс\w*)\b",
        text,
    ):
        return None
    if bool(clocks[0][3]) != bool(clocks[1][3]):
        return None
    times = []
    for clock in clocks:
        h = int(clock[1])
        if clock[3]:
            if not 1 <= h <= 12:
                return None
            h = h % 12 + 12 * (clock[3] == "pm")
        times.append(f"{h:02}:{clock[2]}")
    hours = re.search(r"\b(?:hours?|hrs?|час|часа|часов|часах|ч)\b", text)
    if hours and not re.search(r"\b(?:minutes?|mins?|минут\w*|мин)\b", text):
        return None
    # Explicit night evidence is mandatory when the end precedes the start.
    night = _NIGHT.search(text)
    if _RU.search(text):
        span = f"с {times[0]} до {times[1]}" + (" через полночь" if night else "")
        return span + (" в часах и минутах" if hours else " в минутах")
    span = f"from {times[0]} to {times[1]}" + (" overnight" if night else "")
    return span + (" in hours and minutes" if hours else " in minutes")


_RATE = re.compile(r" *(?:%|(?:percent|процент(?:а|ов)?)\b)")
_UP = re.compile(
    r"\b(?:increas\w*|rais\w*|rose|grew|growth|markup|surcharge|tip|tax|"
    r"увелич\w*|подня\w*|повыс\w*|вырос\w*|рост\w*|подорож\w*|нацен\w*|"
    r"добав\w*|надбав\w*|чаев\w*|налог\w*)\b"
)
_DOWN = re.compile(
    r"\b(?:discount\w*|decreas\w*|reduc\w*|fell|drop\w*|off|cut|"
    r"скид\w*|сни[зж]\w*|уменьш\w*|упал\w*|подешев\w*|выч(?:ти|есть|ет\w*))\b"
)
_PART = re.compile(
    r"\b(?:how much (?:do |did |will )?(?:I |you |we )?save|savings|"
    r"amount (?:of|saved)|discount amount|сколько (?:я |мы )?(?:сэконом\w*|состав\w* скидк\w*)|"
    r"размер скидки|сумм\w* скидки|экономи\w*)\b",
    re.I,
)
_FINAL = re.compile(
    r"\b(?:after|total|pay|paid|new|now|final|left|remaining|result\w*|become\w*|"
    r"после|запла\w*|платить|итог\w*|конеч\w*|нов\w*|теперь|остал\w*|остан\w*|стало|"
    r"получит\w*|к оплате)\b"
)


def _percentages(text):
    text = text.lower().replace("ё", "е")
    nums = _numbers(text, 2)
    if not nums or re.search(
        r"\b(?:original\w*|before|initial\w*|old|used to|including|includes?|extra|"
        r"reverse|compound\w*|points?|how much of|первонач\w*|исходн\w*|обратн\w*|"
        r"включ\w*|раньше|прежн\w*|пункт\w*|до скид\w*|до повыш\w*)\b",
        text,
    ):
        return None
    first, second = nums
    rates = [n for n in nums if _RATE.match(text, n.end())]
    if not rates:
        if re.search(r"\b(?:percentage change|percent change|измен\w*|изменени\w*)\b", text) and (
            re.search(r"\b(?:from|с|от) *$", text[: first.start()])
            and re.search(r"\b(?:to|до) *$", text[first.end() : second.start()])
        ):
            return f"percentage change from {first.group()} to {second.group()}"
        return None
    if len(rates) != 1:
        return None
    rate = rates[0]
    base = second if rate == first else first
    r, b = rate.group().replace(",", "."), base.group().replace(",", ".")
    between = text[_RATE.match(text, rate.end()).end() : base.start()]
    if rate == first and re.search(r"\b(?:to|до|is|was|стало|получил\w*)\b", between):
        return None
    up, down = _UP.search(text), _DOWN.search(text)
    if up and down:
        return None
    part, final = _PART.search(text), _FINAL.search(text)
    if part and final:
        return None
    if part or (
        not (up or down)
        and rate == first
        and re.fullmatch(r" (?:of|от|из) (?:(?:the )?number |числа |суммы )?[$€₽]?", between)
    ):
        return f"{r}% of {b}"
    if not (up or down) or (down and number(r) > 100):
        return None
    # A price given after the adjustment could be the result, not the base.
    if re.search(r"\b(?:after|после)\b", text[: rate.start()]) and (
        rate == first or re.search(r"\b(?:now|теперь|сейчас)\b", text[: base.start()])
    ):
        return None
    if not final and not re.search(r"\b(?:by|на)\s*$", text[: rate.start()]):
        return None
    return f"{'increase' if up else 'decrease'} {b} by {r}%"


_EXTRACT = {"units": _units, "percentages": _percentages, "intervals": _intervals}


class ArgumentExtractor:
    """Compile a candidate intent into one strict request, or return None."""

    def extract(self, text: str, route: str) -> str | None:
        text = clean(text)
        if not text or route not in _EXTRACT or _BLOCK.search(text):
            return None
        if SOLVERS[route](text):
            return text
        return _EXTRACT[route](text)
