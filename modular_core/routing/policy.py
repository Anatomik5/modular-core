"""Deterministic triage. A separate validator checks proposed operations."""

import ast
import re
from modular_core.routing.plans import accept, route

SKIP = ("skip", None)
NEURAL = ("neural", None)


def words(pattern):
    return re.compile(r"\b(?:" + pattern + r")\b").search


# Supported list operations concern values, without ranking or extra filters.
OUTSIDE = words(
    r"positions?|index\w*|indices|places?|first|last|second|third|every|"
    r"позиц\w*|индекс\w*|мест\w*|перв\w*|последн\w*|втор\w*|трет\w*|кажд\w*|"
    r"average|mean|mode|range|span|difference|product|count|how many|frequency|"
    r"средн\w*|мод[ау]|размах\w*|разниц\w*|разност\w*|произведен\w*|количеств\w*|сколько раз|"
    r"positive|negative|unique|distinct|absolute|prime|between|than|except|excluding|not|"
    r"положительн\w*|отрицательн\w*|уникальн\w*|различн\w*|модул\w*|просты\w*|кроме|без|не"
)
OPERATIONS = {
    "SUM": words(r"sum|total|add(?: up)?|сумм\w*|сложи\w*|просуммиру\w*"),
    "MEDIAN": words(r"median|медиан\w*"),
    "MIN": words(
        r"min(?:imum)?|smallest|lowest|least|minimal|миним\w*|наименьш\w*|сам\w+ (?:мал|меньш)\w*"
    ),
    "MAX": words(
        r"max(?:imum)?|largest|biggest|highest|greatest|maximal|максим\w*|наибольш\w*|сам\w+ больш\w*"
    ),
}
EVEN = words(r"even|четн\w*")
ODD = words(r"odd|нечетн\w*")


def list_plan(text):
    if OUTSIDE(text) or re.search("[<>%]", text):
        return SKIP
    ops = [key for key, match in OPERATIONS.items() if match(text)]
    even, odd = bool(EVEN(text)), bool(ODD(text))
    if len(ops) > 1 or (odd and even):
        return SKIP
    if odd or even:
        if ops != ["SUM"]:
            return SKIP
        return "rule", "ODD_SUM" if odd else "EVEN_SUM"
    if not ops:
        # Allow a neural paraphrase only when the request resembles aggregation.
        return (
            NEURAL if words(r"combined|altogether|middle|вместе|всего|середин\w*")(text) else SKIP
        )
    return "rule", ops[0]


UNSUPPORTED = words(
    r"divid\w*|split|ratio|average|mean|percent\w*|equally|half|"
    r"делят|раздел\w*|поровну|средн\w*|процент\w*|половин\w*|дол\w*"
)
TOTAL = words(r"in all|total|altogether|combined|together|sum|всего|вместе|сумм\w*")
GROUP = words(r"each|every|per|кажд\w*|по [0-9]+")
LOSS = words(
    r"left|remain\w*|lost|sold|gave|spent|removed|used|out|away|fewer|less|"
    r"оста\w*|прода\w*|убра\w*|потра\w*|взя\w*|отда\w*|меньше|израсход\w*"
)
JOIN = words(r"and|plus|и|плюс")


def choose(q, role):
    if role is None:
        return SKIP
    text = q.lower().replace("ё", "е")
    if role == "lists":
        return list_plan(text)
    if UNSUPPORTED(text):
        return SKIP
    numbers = re.findall("[0-9]+", text)
    if len(numbers) == 2 and not LOSS(text):
        between = re.split("[0-9]+", text)[1]
        if GROUP(text) and not JOIN(between):
            return "rule", "*".join(numbers)
        if TOTAL(text) and JOIN(between) and not GROUP(text):
            return "rule", "+".join(numbers)
    return NEURAL


def decide(q):
    """Return (action, plan). Invalid or unsupported deterministic plans abstain."""
    role = route(q)
    action, plan = choose(q, role)
    if action == "rule" and not accept(q, role, plan):
        return SKIP
    return action, plan


def factor(raw):
    """Only rewrite two literal products sharing one factor, preserving order."""
    if not re.fullmatch(r"[0-9 ()*+-]{1,90}", raw):
        return
    try:
        expr = ast.parse(raw, mode="eval").body
    except (SyntaxError, ValueError):
        return
    if not isinstance(expr, ast.BinOp) or not isinstance(expr.op, (ast.Add, ast.Sub)):
        return
    products = []
    for node in (expr.left, expr.right):
        if not isinstance(node, ast.BinOp) or not isinstance(node.op, ast.Mult):
            return
        pair = node.left, node.right
        if not all(isinstance(x, ast.Constant) and type(x.value) is int for x in pair):
            return
        products.append([x.value for x in pair])
    a, b = products
    shared = set(a).intersection(b)
    if len(shared) == 1:
        common = shared.pop()
        a.remove(common)
        b.remove(common)
        sign = "+" if isinstance(expr.op, ast.Add) else "-"
        return f"{common}*({a[0]}{sign}{b[0]})"


def guard(q, raw):
    """Reject explicit conflicts. This cannot prove the intent of arbitrary prose."""
    if type(raw) is not str or not 0 < len(raw) <= 100:
        return
    role = route(q)
    action, rule = choose(q, role)
    if action == "skip":
        return
    plan = raw.strip()
    if role == "lists":
        plan = plan.upper()
        if rule and plan != rule:
            return
    else:
        if not accept(q, role, plan):
            plan = factor(plan)
            if not plan:
                return
        text = q.lower().replace("ё", "е")
        if rule and not (("*" in rule and "*" in plan) or ("+" in rule and "+" in plan)):
            return
        if LOSS(text) and "-" not in plan:
            return
        if GROUP(text) and "*" not in plan:
            return
    return plan if accept(q, role, plan) else None
