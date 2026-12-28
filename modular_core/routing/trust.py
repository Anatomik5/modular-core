"""Conservative interpretation checks for calculation records, without model calls."""

import json
import re
from modular_core.core.exchange import Result, question
from modular_core.routing.plans import LIST, accept, compose, route
from modular_core.core.records import describe
from modular_core.routing.policy import EVEN, ODD, OPERATIONS, OUTSIDE, guard, words


_SQUARES = words(r"squares|squared|квадратов|квадраты|квадрата\w*")
_KEEP = re.compile(
    r"\b(?:(?:counting|including|keeping|with|keep|include) (?:all )?"
    r"(?:duplicates|repeats|repetitions)|с учетом (?:всех )?(?:повторов|дубликатов)|"
    r"(?:учитывая|учти|включая|сохраняя|сохрани) (?:все )?(?:повторы|дубликаты))\b"
)
_SUM_CONTEXT = re.compile(
    r"(?:[\s.,?!:]|\b(?:please|find|calculate|sum|total|add|up|of|the|all|from|in|and|"
    r"(?:only )?(?:even|odd)|numbers|values|elements|entries|list|"
    r"сложи|сумм[ауы]|просуммируй|найди|вычисли|чему|равна|все|всех|в|из|и|"
    r"(?:только )?(?:не)?четны[ех]|числа|чисел|значения|значений|элементы|элементов|списк[ае])\b)+"
)
_DISTINCT = re.compile(
    r"\b(?:remove|discard|ignore|eliminate|drop|skip|without|removing|ignoring|excluding)"
    r" (?:all |the )?(?:duplicates?|repeats?|repetitions?)\b|"
    r"\b(?:deduplicat\w*|dedup\w*|distinct|unique|уникальн\w*|различн\w*)\b|"
    r"\b(?:count|take|use|add|include) each (?:number|value|element) (?:only )?once\b|"
    r"\b(?:убра\w*|удал\w*|исключ\w*|убер\w*|без|после удаления)"
    r" (?:все |всех )?(?:повтор\w*|дубл\w*)\b|"
    r"\bкажд\w* (?:число|значение|элемент) (?:только )?(?:по )?(?:один )?раз\b"
)
_AMBIGUOUS = words(
    r"once|twice|occur\w*|appear\w*|exactly|repeated\w*|duplicates?|repeats?|"
    r"встреч\w*|неповтор\w*|повтор\w*|ровно|единствен\w*|раза?|"
    r"square|cub\w*|root\w*|powers?|double\w*|twice|digits?|weighted|rounded|"
    r"квадрат|куб\w*|корн\w*|степен\w*|удво\w*|цифр\w*|взвеш\w*|округл\w*|"
    r"where|before|afterwards|greater|smaller|above|below|multiples?|divisible|"
    r"больше|меньше|кратн\w*|делящ\w*|выше|ниже|удал\w*|исключ\w*|"
    r"exclude\w*|remove\w*|subtract\w*|plus|minus|instead|filter\w*|reverse\w*|"
    r"выч\w*ть|вычти\w*|прибав\w*|минус|плюс|вместо|отфильтр\w*|убер\w*|"
    r"can|whether|must|if|ли|если|except|ignore\w*|rows?|slots?|rank\w*|"
    r"строк\w*|номерах|номеру|номерами|порядков\w*|шаг\w*"
)
_WORD_CONFLICT = words(
    r"average|percent\w*|divid\w*|split|equally|ratio|half|twice|at least|"
    r"not|except|excluding|instead|средн\w*|процент\w*|делит\w*|поровну|"
    r"половин\w*|вдвое|кроме|вместо|не"
)
_LOSS = words(
    r"spent|lost|sold|gave|paid|removed|used|handed out|fewer|less|"
    r"убра\w*|потрат\w*|увез\w*|взя\w*|отда\w*|потеря\w*|меньше|израсход\w*"
)


def _drop(reason):
    return "drop", reason, None


def _replace(operation, operands, value):
    label = (
        "Sum of already squared terms"
        if operation == "sum_of_squares"
        else "Sum of deduplicated values"
    )
    text = label + " " + json.dumps(operands, separators=(",", ":")) + " = " + str(value)
    if len(text.encode()) > 200:
        text = operation + " of input list = " + str(value)
    return "replace", operation, Result("inference", "answer", str(value), text)


def _list_review(q, text, item):
    values = json.loads(LIST.search(q)[0])
    clause = " ".join(LIST.sub(" ", text).split())
    distinct = bool(_DISTINCT.search(clause))
    # Explicit inclusion preserves multiplicity. Allow only a plain or parity sum
    # so stripping this phrase cannot hide a second, unsupported instruction.
    clause, keep = _KEEP.subn(" ", clause)
    if keep and (distinct or not _SUM_CONTEXT.fullmatch(clause)):
        return _drop("unsupported_modifier")
    clause = _DISTINCT.sub(" ", clause)
    squares = bool(_SQUARES(clause))
    if squares:
        clause = re.sub(
            r"\b(?:each|every) (?:value|number|element)\b|"
            r"\bкажд\w* (?:число|значение|элемент)\b",
            " ",
            clause,
        )
    if (
        OUTSIDE(clause)
        or _AMBIGUOUS(clause)
        or re.search(r"[<>=*/%^+²³×÷−]|(?<![a-zа-я])-(?![a-zа-я])", clause)
    ):
        return _drop("unsupported_modifier")
    ops = [name for name, match in OPERATIONS.items() if match(clause)]
    even, odd = bool(EVEN(clause)), bool(ODD(clause))
    if len(ops) != 1 or sum((even, odd, squares, distinct)) > 1:
        return _drop("ambiguous_scope")
    label = ops[0]
    if (even or odd or squares or distinct) and label != "SUM":
        return _drop("compound_scope")
    if squares:
        if re.search(
            r"\b(?:sum|total) (?:is )?squared\b(?! (?:numbers|values|terms)\b)|"
            r"\bсумм\w* в квадрате\b",
            clause,
        ):
            return _drop("unclear_square")
        terms = [v * v for v in values]
        return _replace("sum_of_squares", terms, sum(terms))
    if distinct:
        terms = list(dict.fromkeys(values))
        return _replace("sum_distinct", terms, sum(terms))
    if item is None:
        return _drop("no_record")
    if even or odd:
        label = "EVEN_SUM" if even else "ODD_SUM"
    expected = accept(q, "lists", label)
    if (
        expected
        and item["source"] in ("rule", "lists")
        and item == dict(source=item["source"], **expected.fields())
    ):
        return "pass", "list_match", None
    return _drop("list_conflict")


def _word_review(q, text, item):
    if item["source"] not in ("arithmetic", "rule") or _WORD_CONFLICT(text):
        return _drop("unsupported_word")
    # Recover the final expression only to replay the closed grammar. Match
    # the entire reconstructed record so a stale or edited trace cannot pass.
    basis = item["basis"].removeprefix("Proposed operation, checked math: ")
    op = basis.rsplit("Exact ", 1)[-1].rsplit(" = ", 1)[0]
    plan = guard(q, op)
    if not plan or (_LOSS(text) and "-" not in plan):
        return _drop("operator_conflict")
    expected = accept(q, "arithmetic", plan)
    if expected and item == dict(source=item["source"], **expected.fields()):
        return "pass", "word_consistent", None
    return _drop("word_mismatch")


def review(q, item):
    """Return verdict, reason code and optional replacement for a trusted host.

    Word checks find overt conflicts but do not establish general intent.
    A missing proposal only permits a bounded, explicit list transformation.
    """
    try:
        question(q)
        text = q.lower().replace("ё", "е")
        if item is not None:
            if type(item) is not dict or type(item.get("source")) is not str:
                return _drop("invalid_record")
            if item["source"] in ("math", "python", "calendar", "inventory"):
                if item in describe(compose(q, "trace"))["records"]:
                    return "pass", "tool_match", None
                return _drop("tool_mismatch")
            if item["source"] not in ("rule", "lists", "arithmetic"):
                return _drop("unknown_source")
        role = route(q)
        if role == "lists":
            return _list_review(q, text, item)
        if role == "arithmetic" and item is not None:
            return _word_review(q, text, item)
        return _drop("no_record")
    except (ValueError, KeyError, AttributeError, TypeError, OverflowError):
        return _drop("invalid_input")
