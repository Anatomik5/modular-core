"""Identify one Python snippet and its requested result independently.

Only frame words and formatting are normalized. A complete, unmodified snippet
is passed to the bounded code specialist. No interpreter fallback.
"""

import re

from modular_core.core.inputs import _restricted
from . import code


_PYTHON = re.compile(r"\b(?:python|питон[еа]?)(?:\s*3(?:\.\d{1,2})?(?!\w|\s*[+*/%=-]))?\b", re.I)
_OUTPUT = re.compile(
    r"\b(?:prints?|printed|outputs?|displays?|displayed|shows?|shown|stdout|"
    r"вывод(?:а|е|ит|ится)?|вывед(?:ет|ено|ется|ен)|выда(?:ст|ет)|"
    r"напечат(?:ает|ается|ан[оа]?|ано)|печата(?:ет|ется)|покажет|отобразится|появится)\b",
    re.I,
)
_VALUE = re.compile(
    r"\b(?:value|evaluate|evaluates|calculate|computed?|returns?|"
    r"значени[ея]|вычисли(?:те|ть)?|равн[оа]?|верн[её]т)\b",
    re.I,
)
_RESULT = re.compile(r"\b(?:result|результат[ае]?|итог[ае]?|получится)\b", re.I)
_NUMERIC = re.compile(
    r"\b(?:integer|number|digits|(?:numeric|numerical) (?:answer|result|output|value)|"
    r"числ(?:о|ом|а)|цифрами|числов(?:ой|ое|ого|ым) (?:ответ\w*|результат\w*|итог\w*|значени[ея]))\b",
    re.I,
)
_NO_EXPLANATION = re.compile(
    r"\b(?:no explanations?|without (?:any )?(?:explanations?|commentary)|"
    r"без (?:пояснений|объяснений|комментариев|лишнего текста))\b",
    re.I,
)
_FORMAT = re.compile(
    r"\b(?:only|just|single|one|answer|reply|respond|только|лишь|одно|один|одним|ответ\w*)\b", re.I
)
_PARENS = re.compile(
    r"(?<!\w)\(((?:only |one |just |single )?(?:integer|number)(?: only)?|"
    r"(?:только |одно |одним )?(?:целое |целым )?(?:число|числом))\)",
    re.I,
)
_QUERY = re.compile(
    r"\b(?:what|which|give|provide|find|state|determine|evaluate|calculate|"
    r"како[йея]|каков[оа]?|чему|что|укажи(?:те)?|вычисли(?:те)?|назови(?:те)?|"
    r"определи(?:те)?|напиши(?:те)?|запиши(?:те)?)\b",
    re.I,
)
# Closed vocabulary. Unknown context cannot be discarded as if it were
# harmless prose. No arbitrary dates, extra conditions, numbers or operators.
_OTHER = re.compile(
    r"""(?ix)
    (?: python|a|an|the|this|its|it|following|given|above|below|here|there|you|your|
    from|of|to|on|in|at|with|as|for|by|during|when|upon|using|
    will|would|does|do|did|is|are|should|must|be|being|please|
    code|program|script|statement|expression|snippet|fragment|line|block|console|screen|
    run|runs|running|execute[ds]?|executing|execution|evaluating|produces?|produced|
    final|exact|single|only|just|one|integer|number|numeric|numerical|digits|
    write|specify|report|determine|return|give|provide|respond|reply|answer|format|
    в|на|у|для|из|при|к|от|по|как|с|вот|здесь|ниже|выше|чему|лишь|только|виде|
    будет|он[ао]?|дан[оа]?|следующ(?:ий|ая|ее|его|ей|ем)|
    эт(?:от|а|о|ой|ого|ом|у)|привед[её]нн(?:ый|ая|ое|ого|ой|ом)|данн(?:ый|ая|ое|ого|ой|ом)|
    код[ае]?|программ[аеуы]|фрагмент[ае]?|скрипт[ае]?|строк[еаиу]|выражени[еяи]|
    запуск[ае]?|запуст(?:ят|ит|ить|и|ите)|запущен[ао]?|выполнени[еия]|выполн(?:ит|ят|ен[оа]?|и|ите|ить)|
    выполня(?:ет|ют|ется)|исполняется|работ[ые]|экран[ае]?|консол[иь]|интерпретатор[ае]?|
    ответ(?:ь|ьте|а|е|ом)?|требуется|нуж(?:ен|но)|дай(?:те)?|формат[ае]?|
    числ(?:о|ом|а)|числов(?:ой|ое|ым)|цел(?:ое|ым|ого)|од(?:но|ним|ин|ного)|итогов(?:ое|ый)|
    единственн(?:ое|ым)|цифрами|пожалуйста)
    """
)
# The first atom and the final closing delimiter or number bound unquoted
# code. Any unsupported remainder still has to pass the frame checks.
_START = re.compile(
    r"(?<!\w)(?:[a-zA-Z_]\w*(?:\(|\s*=(?!=))|(?:print|len|int|sum|range|min|max)\s*\("
    r"|[0-9\[\x22\x27(~+-])"
)
_END = re.compile(r"""[0-9)\]'"]""")
_MARKS = ("`", "«", "»", "“", "”")


def _separate(q):
    if "`" in q:
        if q.count("`") == 2:
            left, source, right = q.split("`")
        elif q.count("```") == 2 and q.count("`") == 6:
            left, source, right = q.split("```")
            lang = re.match(r"python(?:3)?\s+", source, re.I)
            if lang:
                left += " Python "
                source = source[lang.end() :]
        else:
            return None
    elif any(c in q for c in _MARKS[1:]):
        pair = next(
            (
                (a, b)
                for a, b in [("«", "»"), ("“", "”")]
                if q.count(a) == q.count(b) == 1 and q.index(a) < q.index(b)
            ),
            None,
        )
        if not pair:
            return None
        left, tail = q.split(pair[0])
        source, right = tail.split(pair[1])
    else:
        masked = _PYTHON.sub(lambda m: " " * len(m[0]), q)
        masked = _PARENS.sub(lambda m: " " * len(m[0]), masked)
        start = _START.search(masked)
        if not start:
            return None
        ends = list(_END.finditer(masked, start.start()))
        if not ends:
            return None
        lo, hi = start.start(), ends[-1].end()
        left, source, right = q[:lo], q[lo:hi], q[hi:]
        if source[0] in "+-~" and not re.search(
            r"(?i)(?:[:?]|\b(?:is|of|равно|вычисли|evaluate))\s*$", left
        ):
            return None
        if source[-1].isdigit() and right.startswith("."):
            return None  # could be a Python float
    source = source.strip()
    if not source or len(source) > 360 or "`" in source:
        return None
    return source, (left + " " + right).strip()


def _intent(frame):
    if not _PYTHON.search(frame) or frame.count("?") > 1:
        return None
    text = _PARENS.sub(r"\1", _PYTHON.sub("python", frame))
    text = _NO_EXPLANATION.sub(" ", text)
    text = re.sub(r"\bwhat['’]s\b", "what is", text, flags=re.I)
    text = re.sub(
        r"\breturn (?=(?:just |only |one |a single |an integer|the number))",
        "give ",
        text,
        flags=re.I,
    )
    text = re.sub(
        r"\bafter (?:running|executing)\b|\bпосле (?:запуска|выполнения)\b", " ", text, flags=re.I
    )
    text = " ".join(text.casefold().split())
    if not _NUMERIC.search(text) or re.search(r"\b(?:line number|number of|which line)\b", text):
        return None
    for word in re.findall(r"\w+|[^\w\s.,:;?!]", text):
        if not any(p.fullmatch(word) for p in (_OTHER, _VALUE, _RESULT, _OUTPUT, _QUERY)):
            return None
    # "What integer..." already requests a number. A plain yes/no question
    # about whether something is an integer does not.
    if not (_QUERY.search(text) or _FORMAT.search(text)):
        return None
    if re.search(r"\b(?:ли|is it|is the output|would it|will it)\b", text) and not _QUERY.search(
        text
    ):
        return None
    if re.search(r"\b(?:returns?|верн[её]т)\b", text):
        return "expression" if not _OUTPUT.search(text) else None
    if _OUTPUT.search(text):
        return "print"
    if _VALUE.search(text) or "expression" in text or "выражени" in text:
        return "expression"
    if _RESULT.search(text):
        return "result"
    if "what is" in text:
        return "expression"
    if _FORMAT.search(text) and not re.search(r"\b(?:како[йея]|what|which|что)\b", text):
        return "print"
    return None


def solve(question: str) -> str | None:
    """Decline unrecognized framing before submitting a single bounded snippet."""
    if (
        type(question) is not str
        or len(question) > 520
        or _restricted(question)
        or len(question.encode()) > 520
        or any(c in question for c in "\r\n\t")
    ):
        return None
    parts = _separate(question.strip())
    if not parts:
        return None
    source, frame = parts
    mode = _intent(frame)
    if not mode:
        return None
    if mode == "result":
        mode = "print" if re.search(r"\bprint\s*\(", source) else "expression"
    if mode == "print":
        prompt = f"Python: `{source}`. What is printed? Number only."
    else:
        prompt = f"In Python, what is the value of `{source}`? Number only."
    return code.solve(prompt)
