"""Adapt existing bounded calculators and locally installed data to v1."""

import json, re
from datetime import date
from pathlib import Path
from modular_core.experts.checker import inspect_expression
from modular_core.experts import code, framing
from modular_core.core.exchange import Hub, Result, plain, require

ROOT = Path(__file__).resolve().parent
ISO = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
ID = re.compile(r"(?<!\w)[A-Z]{2}-[0-9]{3}(?!\w)", re.I)
MATH = re.compile(
    r"(?ix)\s*(?:(?:please\s+)?(?:compute|calculate|evaluate|solve|what\s+is|find\s+the\s+value\s+of|"
    r"вычисли(?:те)?|посчитай(?:те)?|чему\s+равно|сколько(?:\s+будет)?|найди(?:те)?\s+значение)"
    r"(?:\s+(?:выражения|the\s+expression))?\s*:?\s*)?"
    r"([()0-9 +*×−-]+)\s*[?=.!]?\s*"
)


def math(q):
    m = MATH.fullmatch(q)
    if not m or ISO.search(q):
        return
    expr = m[1].strip().translate(str.maketrans("×−", "*-"))
    if not re.search(r"\d\s*\)?\s*[-+*]", expr) or "**" in expr:
        return
    evidence = inspect_expression(expr, "math")
    if evidence and re.fullmatch(r"-?\d+", evidence["value"]):
        return Result("calculation", "answer", evidence["value"], expr)


def python(q):
    if not re.search(r"(?i)\b(?:python|питон\w*)\b", q):
        return
    value = None
    for prompt in (q, q + " Number only."):
        value = framing.solve(prompt)
        if value is None:
            value = code.solve(prompt)
        if value is not None:
            break
    if value is not None:
        return Result(
            "calculation", "answer", value, "Python integer output via bounded interpreter"
        )


def days(q):
    found = ISO.findall(q)
    if len(found) != 2 or not re.search(r"(?i)\b(?:days?|дней|дня|день|суток)\b", q):
        return
    if re.search(
        r"(?i)\b(?:business|working|workdays?|weekdays?|рабоч\w*|выходн\w*|празднич\w*)\b", q
    ):
        return
    try:
        start, end = map(date.fromisoformat, found)
    except ValueError:
        return
    if start > end:
        return
    # A duration is a fact. It is not an assertion about inclusion of endpoints.
    return Result(
        "calculation",
        "elapsed_days",
        str((end - start).days),
        f"{end} minus {start}, start excluded",
    )


def catalog(rows):
    require(type(rows) is dict and 1 <= len(rows) <= 128)
    table = {}
    for ref, payload in rows.items():
        require(type(ref) is str and ID.fullmatch(ref) and ref == ref.upper())
        require(type(payload) is dict and set(payload) == {"bin", "pickup"})
        cell = plain(payload["bin"], 16)
        clock = plain(payload["pickup"], 5)
        require(
            re.fullmatch("[A-Z][0-9]{1,3}", cell)
            and re.fullmatch("(?:[01][0-9]|2[0-3]):[0-5][0-9]", clock)
        )
        table[ref] = (cell, clock)

    def get(q):
        ids = ID.findall(q.upper())
        if len(ids) != 1 or ids[0] not in table:
            return
        cell, time = table[ids[0]]
        return Result(
            "fact", "warehouse", f"bin={cell}, pickup={time}", f"Local inventory record {ids[0]}"
        )

    return get


def inventory(path=None):
    p = ROOT / "inventory.json" if path is None else Path(path)
    require(
        not str(p).startswith(("\\\\", "//"))
        and not p.is_symlink()
        and p.is_file()
        and p.stat().st_size <= 16384
    )
    return catalog(json.loads(p.read_bytes()))


def default_hub(path=None):
    hub = Hub()
    for name, fn in [
        ("math", math),
        ("python", python),
        ("calendar", days),
        ("inventory", inventory(path)),
    ]:
        hub.mount(name, fn)
    return hub
