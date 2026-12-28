"""Shared input and exact numeric formatting for opt-in calculations."""

from fractions import Fraction
import re

from ..core.exchange import question

NUMBER = r"[0-9]{1,11}(?:[.,][0-9]{1,8})?"


def clean(text: str) -> str:
    try:
        question(text)
    except ValueError:
        return ""
    text = " ".join(text.split())
    # A comma followed by three digits may be an English thousands separator.
    if not re.search("[а-яёА-ЯЁ]", text) and re.search(r"[1-9][0-9]*,[0-9]{3}(?![0-9])", text):
        return ""
    return re.sub(r"[.?!]$", "", text).strip()


def number(token: str) -> Fraction:
    return Fraction(token.replace(",", "."))


def display(value: Fraction) -> str:
    """Use a finite decimal where possible. Never silently round a repeating fraction."""
    whole, remainder = divmod(abs(value.numerator), value.denominator)
    digits = ""
    while remainder:
        if len(digits) == 40:
            return str(value)
        digit, remainder = divmod(remainder * 10, value.denominator)
        digits += str(digit)
    sign = "-" if value < 0 else ""
    return sign + str(whole) + ("." + digits if digits else "")
