"""Bounded bilingual intent cues. Choosing a family never authorizes arithmetic."""

import re

from ..experts._calculation import clean
from ..experts.units import _lookup

_BLOCK = re.compile(
    r"\b(?:not|no|never|without|except|instead|can['’]t|\w+n['’]t|не|нет|без|кроме|вместо|"
    r"translate|translation|spell|quote|rewrite|example|ignore|pretend|phrase|sentence|"
    r"operation|write|compose|formula|английск\w*|русск\w*|немецк\w*|перевод текста|"
    r"язык\w*|перефраз\w*|фраз\w*|цитат\w*|пример\w*|игнор\w*|напиш\w*|формул\w*|"
    r"code|python|код\w*|regex|round\w*|округл\w*|plus|minus|times|плюс|минус|"
    r"at least|at most|or|или|then|затем|потом)\b|[<>«»“”\"=+*/×÷−]|(?<!\d)-\s*\d",
    re.I,
)
_CLOCK = re.compile(r"[0-9]:[0-9]")
_PERCENT = re.compile(
    r"%|\b(?:percent(?:age)?s?|процент[а-яё]*|relative change|относительное изменение)\b",
    re.I,
)
_CONVERT = re.compile(
    r"\b(?:convert\w*|express\w*|how many|how much|in|into|to|as|equals?|"
    r"перев\w*|выраз\w*|пересчит\w*|сколько|в|во|это|равн\w*)\b",
    re.I,
)


class SemanticRouter:
    """Return a candidate capability or abstain. No embeddings or model weights."""

    def route(self, text: str) -> str | None:
        text = clean(text)
        if not re.search("[0-9]", text) or _BLOCK.search(text):
            return None
        clock = _CLOCK.search(text)
        rate = _PERCENT.search(text)
        if clock and rate:
            return None
        if clock:
            return "intervals"
        if rate:
            return "percentages"
        words = re.findall("[а-яёa-z]+", text, re.I)
        if _CONVERT.search(text) and sum(bool(_lookup(w)) for w in words) >= 2:
            return "units"
        return None
