"""A part of a base, one percentage adjustment, or signed relative change."""

import re

from ..core.exchange import Result
from ._calculation import NUMBER, clean, display, number

_RATE = rf"(?P<rate>{NUMBER})(?: *%| (?:percent|процент(?:а|ов)?))"
_BASE = rf"(?P<base>{NUMBER})"
_PART = (
    r"(?:(?:what is|what's|how much is|calculate|find|сколько(?: будет| составляет| составит)?|"
    r"вычисли(?:те)?|найди(?:те)?|чему равно) )?"
    rf"{_RATE} (?:of|от) (?:числа )?{_BASE}"
)
_ADJUST = (
    rf"(?P<op>increase|decrease|reduce|увелич(?:ь|ьте|ить)|уменьш(?:и|ите|ить)|"
    rf"повысь(?:те)?|снизь(?:те)?) (?:число )?{_BASE} (?:by|на) {_RATE}"
)
_AFTER = (
    rf"(?:(?:what is|сколько будет) )?{_BASE} "
    rf"(?P<op>increased by|decreased by|reduced by|после увеличения на|после уменьшения на) "
    rf"{_RATE}"
)
_CHANGE = (
    r"(?:(?:what is|what's|calculate|find) (?:the )?(?:signed )?|"
    r"(?:какое|каково|найди(?:те)?|вычисли(?:те)?) )?"
    r"(?:(?:percent(?:age)?|relative) change from|"
    r"by what percent(?:age)? did (?:it|the (?:number|value)) change from|"
    r"(?:процентное изменение|относительное изменение(?: в процентах)?|"
    r"изменение в процентах|на сколько процентов изменилось(?: число)?) (?:с|от)) "
    rf"{_BASE} (?:to|до) (?P<end>{NUMBER})(?: in percent| в процентах)?"
)


def solve(text: str) -> Result | None:
    text = clean(text).lower()
    if m := re.fullmatch(_CHANGE, text):
        base, end = number(m["base"]), number(m["end"])
        if not base:
            return None
        value = display((end - base) * 100 / base) + "%"
        basis = f"({display(end)} - {display(base)}) / {display(base)} × 100% = {value}"
    elif m := re.fullmatch(_PART, text):
        base, rate = number(m["base"]), number(m["rate"])
        value = display(base * rate / 100)
        basis = f"{display(rate)}% × {display(base)} = {value}"
    elif (m := re.fullmatch(_ADJUST, text)) or (m := re.fullmatch(_AFTER, text)):
        base, rate = number(m["base"]), number(m["rate"])
        up = m["op"].startswith(("increase", "увелич", "повысь", "после увеличения"))
        value = display(base * (100 + rate if up else 100 - rate) / 100)
        basis = f"{display(base)} × (1 {'+' if up else '-'} {display(rate)}%) = {value}"
    else:
        return None
    return Result("calculation", "percentages", value, basis)
