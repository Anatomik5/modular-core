"""Route from the question alone. Treat model output as untrusted data."""

import ast
from collections import Counter
from dataclasses import replace
from datetime import date
import json
import re
from modular_core.experts.checker import inspect_expression
from modular_core.experts import framing
from modular_core.core.exchange import Hub, Result, digest, question
from modular_core.experts.builtin import default_hub, ID, ISO
from modular_core.core.inputs import validate_prompt

MODES = ("trace", "proposal")
SYSTEMS = {
    "arithmetic": (
        "Translate a word problem to one arithmetic expression. Use each given integer exactly once. "
        "Only digits, +, -, *, parentheses. No equals sign, explanation or result. "
        "Example: 5 bags of 8 apples, 3 eaten => 5*8-3. "
        "Было 9 книг, купили 2 набора по 6 => 9+2*6. If unsuitable output NONE."
    ),
    "lists": (
        "Pick one function for the requested operation on the list of integers. "
        "Output just one label: SUM, MIN, MAX, MEDIAN, EVEN_SUM (sum of even values), "
        "ODD_SUM (sum of odd values), or NONE for unsupported questions. "
        "Example: сумма нечётных чисел => ODD_SUM. No code or commentary."
    ),
}
LIST = re.compile(r"\[\s*-?[0-9]{1,6}(?:\s*,\s*-?[0-9]{1,6}){1,15}\s*\]")
COUNT = re.compile(
    r"\b(?:how many|how much|total|left|remain\w*|altogether|in all|сколько|"
    r"итог\w*|остал\w*|всего|сумм\w*|посчитай\w*|найди\w*|вычисли\w*)\b",
    re.I,
)
GUIDE = (
    "\nUse only the supplied steps for calculations. Do not add intermediate numbers. "
    "Check whether an inferred operation matches the request."
)


def route(q):
    question(q)
    if (
        ID.search(q)
        or ISO.search(q)
        or re.search(r"(?i)\b(python|питон\w*)\b", q)
        or default_hub().prepare(q).records
    ):
        return None
    match = LIST.search(q)
    if match and not re.search(r"[\d\[\]]", q[: match.start()] + q[match.end() :]):
        return "lists"
    if (
        COUNT.search(q)
        and 2 <= len(re.findall("[0-9]+", q)) <= 4
        and not re.search(r"[\[\]:%/×*+=−-]|\d[.,]\d|\d{7}|\d[a-zA-Z]|[a-zA-Z]\d", q)
    ):
        return "arithmetic"
    return None


def calculation(q, raw):
    if not re.fullmatch(r"[0-9() +*-]{1,90}", raw):
        return
    if Counter(re.findall("[0-9]+", q)) != Counter(re.findall("[0-9]+", raw)):
        return
    try:
        tree = ast.parse(raw, mode="eval")
    except (ValueError, SyntaxError):
        return
    if any(
        type(n) not in (ast.Expression, ast.BinOp, ast.Constant, ast.Add, ast.Sub, ast.Mult)
        for n in ast.walk(tree)
    ):
        return
    data = inspect_expression(raw, "math")
    if data:
        basis = data["reason"]
        if len(basis.encode()) > 158 or "…" in basis:
            basis = raw + " = " + data["value"]
        return data["value"], basis


def aggregate(q, label):
    values = json.loads(LIST.search(q)[0])
    if label in ("EVEN_SUM", "ODD_SUM", "SUM"):
        subset = [x for x in values if label == "SUM" or x % 2 == int(label == "ODD_SUM")]
        answer = sum(subset)
    elif label in ("MIN", "MAX", "MEDIAN"):
        subset = sorted(values)
        if label == "MEDIAN" and len(values) % 2 == 0:
            return
        answer = subset[{"MIN": 0, "MAX": -1, "MEDIAN": len(values) // 2}[label]]
    else:
        return
    return str(answer), f"{label} {subset} = {answer}"


def accept(q, name, raw):
    if type(raw) is not str or len(raw) > 100 or name not in SYSTEMS or name != route(q):
        return
    try:
        result = (
            aggregate(q, raw.strip().upper()) if name == "lists" else calculation(q, raw.strip())
        )
        if result:
            value, basis = result
            return Result(
                "inference", "answer", value, "Proposed operation, checked math: " + basis
            )
    except (ValueError, OverflowError):
        return


def enrich(q, row):
    item = json.loads(row)
    src = item.pop("source")
    old = Result(**item)
    evidence = None
    if src == "math":
        evidence = inspect_expression(old.basis, "math")
    elif src == "python":
        parts = framing._separate(q.strip())
        if parts:
            expr = parts[0].strip()
            wrapper = re.fullmatch(r"print\s*\((.*)\)", expr)
            evidence = inspect_expression(wrapper[1] if wrapper else expr, "python")
    elif src == "calendar":
        a, b = map(date.fromisoformat, ISO.findall(q))
        return src, replace(
            old, basis=old.basis + f". Ordinals: {b.toordinal()} - {a.toordinal()} = {old.value}"
        )
    if (
        evidence
        and evidence["value"] == old.value
        and len(evidence["reason"].encode()) <= 200
        and "…" not in evidence["reason"]
    ):
        return src, replace(old, basis=evidence["reason"])
    return src, old


def compose(q, mode, proposal=None):
    question(q)
    if mode not in MODES:
        raise ValueError("Unknown mode")
    packet = default_hub().prepare(q)
    hub = Hub()
    for line in packet.records:
        source, item = enrich(q, line)
        hub.mount(source, lambda _, item=item: item)
    if (
        mode == "proposal"
        and proposal
        and proposal["question"] == digest(q)
        and proposal["stop"] == "eos"
    ):
        name = proposal["engine"]
        if name in SYSTEMS:
            hub.mount(name, lambda text: accept(text, name, proposal["text"]))
    final = hub.prepare(q)
    guide = GUIDE if final.records else ""
    return validate_prompt(final.prompt() + guide)
