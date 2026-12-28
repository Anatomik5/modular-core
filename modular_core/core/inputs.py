"""Input bounds and common sensitive markers. This filter cannot detect all private data."""

import re, unicodedata

REF = re.compile(r"@\{([a-zA-Z][a-zA-Z0-9_-]{0,31})\}")


BLOCK = re.compile(r"(?i)\b(?:passwords?|парол\w*|tokens?|токен\w*)\b")


_PRIVATE = re.compile(
    r"\b(?:notes?|notebook|diary|private|personal|confidential|secrets?|credentials?|"
    r"passphrases?|bearer|api[ -]*keys?|access[ -]*keys?|pin[ -]*code|verification code|"
    r"bank account|credit card|phone number|passport|my (?:profile|memory|history)|"
    r"замет\w*|записк\w*|личн\w*|приват\w*|конфиденц\w*|секрет\w*|дневник\w*|"
    r"ключ\s*api|код подтверждения|пин\s*код|паспорт\w*|мои данные|мо[яюйи] памят\w*|"
    r"номер (?:телефона|карты)|запомни\w*)\b|@|(?:\d[ -]?){12}|"
    r"(?:^|\n)\s*/|<\|[^<>]*\|>|(?:^|\s)(?:[a-z]:\\|/home/|/users/)",
    re.I,
)


def _restricted(s):
    folded = unicodedata.normalize("NFKC", s).replace("_", " ")
    return (
        REF.search(s)
        or BLOCK.search(folded)
        or _PRIVATE.search(folded)
        or any(unicodedata.category(c) in ("Cs", "Cf", "Cc") and c not in "\t\r\n" for c in s)
    )


def validate_prompt(prompt):
    if (
        type(prompt) is not str
        or not prompt.strip()
        or len(prompt) > 1100
        or len(prompt.encode("utf-8")) > 1100
        or "<|" in prompt
        or any((ord(c) < 32 and c != "\n") or 127 <= ord(c) < 160 for c in prompt)
    ):
        raise ValueError("Expected plain text, at most 1100 UTF-8 bytes")
    return prompt
