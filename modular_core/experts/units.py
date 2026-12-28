"""Convert one nonnegative quantity within a known dimension."""

import re
from fractions import Fraction

from ..core.exchange import Result
from ._calculation import NUMBER, clean, display, number

# Integer scales in millimetres, milligrams, seconds and bytes respectively.
_SCALES = {
    "length": {"mm": 1, "cm": 10, "dm": 100, "m": 1000, "km": 1_000_000},
    "mass": {"mg": 1, "g": 1000, "kg": 1_000_000, "t": 1_000_000_000},
    "time": {"s": 1, "min": 60, "h": 3600},
    "data": {"B": 1, "KiB": 1024, "MiB": 1024**2, "GiB": 1024**3},
}
_SYMBOLS = {
    symbol: (dimension, scale)
    for dimension, group in _SCALES.items()
    for symbol, scale in group.items()
}
_WORDS = {
    "mm": "мм миллиметр миллиметра миллиметры миллиметров миллиметрах millimeters? millimetres?",
    "cm": "см сантиметр сантиметра сантиметры сантиметров сантиметрах centimeters? centimetres?",
    "dm": "дм дециметр дециметра дециметры дециметров дециметрах decimeters? decimetres?",
    "m": "м метр метра метры метров метрах meters? metres?",
    "km": "км километр километра километры километров километрах kilometers? kilometres?",
    "mg": "мг миллиграмм миллиграмма миллиграммы миллиграммов миллиграммах milligrams?",
    "g": "г грамм грамма граммы граммов граммах grams?",
    "kg": "кг килограмм килограмма килограммы килограммов килограммах kilograms?",
    "t": "т тонна тонну тонны тонн тоннах tonnes?",
    "s": "с сек секунда секунду секунды секунд секундах secs? seconds?",
    "min": "мин минута минуту минуты минут минутах mins? minutes?",
    "h": "ч час часа часы часов часах hrs? hours?",
    "B": "Б байт байта байты байтов байтах bytes?",
    "KiB": "КиБ кибибайт кибибайта кибибайты кибибайтов кибибайтах kibibytes?",
    "MiB": "МиБ мебибайт мебибайта мебибайты мебибайтов мебибайтах mebibytes?",
    "GiB": "ГиБ гибибайт гибибайта гибибайты гибибайтов гибибайтах gibibytes?",
}


_ABBR = {}
_ALIASES = {}
for _symbol, _words in _WORDS.items():
    _abbr, *_names = _words.split()
    _ABBR[_abbr] = _symbol
    for _name in _names:
        _ALIASES[_name.removesuffix("?")] = _symbol
        if _name.endswith("s?"):
            _ALIASES[_name[:-2]] = _symbol


def _lookup(token):
    if token in _SYMBOLS:
        return token
    return _ABBR.get(token) or _ALIASES.get(token.lower())


_UNIT = r"[a-zа-яё]+"
_QUANTITY = rf"(?P<n>{NUMBER}) *(?P<src>{_UNIT})"
_TARGET = rf"(?P<dst>{_UNIT})"
_PATTERNS = (
    rf"(?:(?:convert|what is|how much is|переведи(?:те)?|перевести|вырази(?:те)?|"
    rf"сколько(?: будет)?) )?"
    rf"{_QUANTITY} (?:in|to|into|в|это сколько) {_TARGET}",
    rf"(?:how many|сколько) {_TARGET} (?:(?:are there |are |is )?in|в) {_QUANTITY}",
    rf"{_QUANTITY} (?:is |equals )?how many {_TARGET}",
)


def solve(text: str) -> Result | None:
    text = clean(text)
    for pattern in _PATTERNS:
        if match := re.fullmatch(pattern, text, re.I):
            src, dst = _lookup(match["src"]), _lookup(match["dst"])
            if not src or not dst or _SYMBOLS[src][0] != _SYMBOLS[dst][0]:
                return None
            amount = number(match["n"])
            ratio = Fraction(_SYMBOLS[src][1], _SYMBOLS[dst][1])
            value = f"{display(amount * ratio)} {dst}"
            basis = f"{display(amount)} {src} × ({display(ratio)} {dst}/{src}) = {value}"
            return Result("calculation", "units", value, basis)
    return None
