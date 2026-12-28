"""Interpret one complete, explicitly requested Python integer result.

No compiler or dynamic dispatch of names and attributes from the snippet.
Only a small set of operations on bounded, built-in values is supported.
"""

import ast
from io import StringIO
import operator as op
import re
import tokenize

from modular_core.core.inputs import _restricted


_SUFFIX = re.compile(
    r"(?:^|\s)(?:(?:(?:give|return|write|output|reply with|respond with|answer with) )?"
    r"(?:(?:only|just) )?(?:(?:the|a|an|one|single|one single) )?(?:exact )?(?:integer|number|numeric answer)"
    r"(?: only)?(?:,? (?:no|without) explanation)?|"
    r"(?:(?:ответ(?:ь|ьте)?|дай(?:те)?|укажи(?:те)?|напиши(?:те)?|выведи(?:те)?)[: ]+)?"
    r"(?:(?:только|лишь) )?(?:(?:одно|одним) )?(?:целое |целым )?"
    r"(?:число|числом)(?:,? без (?:пояснений|объяснений))?)[.!]?$",
    re.I,
)
_PY = re.compile(r"\b(?:python|питон[ае]?)(?: ?3(?:\.\d{1,2})?)?\b", re.I)
_OUTPUT = re.compile(
    r"\b(?:print(?:s|ed)?|outputs?|display(?:s|ed)?|show(?:s|n)?|"
    r"выве(?:дет|дется|дено)|выдаст|вывод(?:а|ит|ится)?|напечата(?:ет|но|ется)|"
    r"печата(?:ет|ется)|покажет|отобразится)\b",
    re.I,
)
_EVAL = re.compile(
    r"\b(?:what is|value|evaluate|compute|result|returns?|"
    r"вычисли(?:те)?|значени[ея]|чему равн[оа]?|результат|верн[её]т)\b",
    re.I,
)
_WORD = re.compile(
    r"""(?ix)
    (?:python|in|on|of|a|an|the|this|following|what|which|is|will|be|does|do|by|for|from|as|when|it|
    code|program|snippet|line|script|statement|expression|run|runs|running|execute[ds]?|executing|
    value|evaluate|compute|result|returns?|number|integer|please|
    в|на|для|из|при|от|по|с|что|како[йея]|чему|равн[оа]?|будет|он[ао]?|эт(?:от|а|о|ой|ого)|
    следующ(?:ий|ая|ее|его|ей)|код[ае]?|программ[аы]|фрагмент[ае]?|строк[аи]|скрипт[ае]?|
    выражени[ея]|выполня(?:ет|ют|ется)|выполнени[ия]|запуск[ае]|запускают|запущен|
    значени[ея]|вычисли(?:те)?|результат|верн[её]т|целое|число|пожалуйста)
    """
)
_PLAIN = re.compile(r"(?<!\w)(?:print\s*\(|[A-Za-z_]\w*(?:\(|\s*=(?!=))|[\d\[\(\x22\x27~+-])")
_EXPRESSIONS = (
    ast.Constant,
    ast.Name,
    ast.Load,
    ast.BinOp,
    ast.UnaryOp,
    ast.BoolOp,
    ast.Compare,
    ast.IfExp,
    ast.List,
    ast.Tuple,
    ast.Subscript,
    ast.Slice,
    ast.Call,
    ast.Attribute,
    ast.And,
    ast.Or,
)
_BINARY = {
    ast.Add: op.add,
    ast.Sub: op.sub,
    ast.Mult: op.mul,
    ast.FloorDiv: op.floordiv,
    ast.Mod: op.mod,
    ast.Pow: op.pow,
    ast.LShift: op.lshift,
    ast.RShift: op.rshift,
    ast.BitAnd: op.and_,
    ast.BitOr: op.or_,
    ast.BitXor: op.xor,
}
_UNARY = {ast.USub: op.neg, ast.UAdd: op.pos, ast.Invert: op.invert, ast.Not: op.not_}
_COMPARE = {
    ast.Eq: op.eq,
    ast.NotEq: op.ne,
    ast.Lt: op.lt,
    ast.LtE: op.le,
    ast.Gt: op.gt,
    ast.GtE: op.ge,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
}
_NODES = _EXPRESSIONS + tuple(_BINARY) + tuple(_UNARY) + tuple(_COMPARE)
_CALLS = {
    "len": len,
    "sum": sum,
    "min": min,
    "max": max,
    "abs": abs,
    "int": int,
    "bool": bool,
    "range": range,
    "list": list,
    "tuple": tuple,
    "sorted": sorted,
    "all": all,
    "any": any,
}
_METHODS = {
    str: {
        "count": str.count,
        "index": str.index,
        "find": str.find,
        "strip": str.strip,
        "lower": str.lower,
        "upper": str.upper,
        "split": str.split,
        "replace": str.replace,
    },
    list: {"count": list.count, "index": list.index},
    tuple: {"count": tuple.count, "index": tuple.index},
}
_MUTATE = {
    "append": list.append,
    "extend": list.extend,
    "insert": list.insert,
    "reverse": list.reverse,
    "sort": list.sort,
}
_NAMES = frozenset({"print", *_CALLS})


def _require(ok):
    if not ok:
        raise ValueError("Unsupported Python question")


def _source(question):
    _require(
        type(question) is str
        and 0 < len(question) <= 520
        and not _restricted(question)
        and len(question.encode()) <= 520
        and not any(c in question for c in "\r\n\t")
    )
    q = question.strip()
    suffix = _SUFFIX.search(q)
    _require(
        suffix
        and re.search(
            r"\b(?:only|just|one|single|give|return|answer|write|output|reply|"
            r"только|лишь|одно|одним|ответ\w*|укажи\w*|напиши\w*)\b",
            suffix[0],
            re.I,
        )
    )
    body = q[: suffix.start()].strip()
    if body.count("`") == 2:
        before, source, after = body.split("`")
        frame = before + " " + after
    else:
        _require("`" not in body)
        # Scan only to the first programming token, skipping the version in
        # "Python 3". Never accept a solvable suffix of unsupported code.
        masked = _PY.sub(lambda m: " " * len(m[0]), body)
        start = _PLAIN.search(masked)
        _require(start)
        frame = body[: start.start()]
        source = body[start.start() :].removesuffix("?").strip()
        _require(not re.search(r"(?i)\bpython\s+3\s*[-+*/]", body))
        if source.startswith(("+", "-", "~")):
            _require(re.search(r"(?i)(?:[:?]|\b(?:is|of|равно|вычисли|evaluate))\s*$", frame))
        ending = re.search(
            r"(?<=\))\s+(?:output|print|display|in python(?: 3)?|в python(?: 3)?)$", source, re.I
        )
        if ending:
            frame += ending[0]
            source = source[: ending.start()]
        if source.endswith(")."):
            source = source[:-1]
    _require(_PY.search(frame))
    frame = _PY.sub("python", frame).strip()
    _require(
        all(
            _WORD.fullmatch(w) or _OUTPUT.fullmatch(w)
            for w in re.findall(r"\w+|[^\w\s.?:,;]", frame)
        )
    )
    source = source.strip()
    _require(0 < len(source) <= 360)
    return source, frame


def _size(x, depth=0):
    _require(depth <= 4)
    if type(x) in (int, bool):
        _require(x.bit_length() <= 128)
        return 1
    if x is None:
        return 1
    if type(x) is str:
        _require(len(x) <= 128)
        return 1 + len(x)
    if type(x) is range:
        _require(len(x) <= 128 and all(v.bit_length() <= 128 for v in (x.start, x.stop, x.step)))
        return 1 + len(x)
    _require(type(x) in (list, tuple) and len(x) <= 128)
    total = 1
    for child in x:
        total += _size(child, depth + 1)
        _require(total <= 384)
    return total


def _binary(kind, a, b):
    seq = (str, list, tuple)
    if type(a) in seq or type(b) in seq:
        if kind is ast.Add:
            _require(type(a) is type(b) and len(a) + len(b) <= 128)
        else:
            if type(b) in seq:
                a, b = b, a
            _require(
                kind is ast.Mult
                and type(b) is int
                and abs(b) <= 128
                and len(a) * max(b, 0) <= 128
                and _size(a) * max(b, 0) <= 384
            )
    else:
        _require(type(a) in (int, bool) and type(b) in (int, bool))
        if kind in (ast.LShift, ast.RShift, ast.Pow):
            _require(0 <= b <= 128)
            if kind is ast.Pow:
                _require(abs(a) <= 1 or a.bit_length() * b <= 256)
    return _BINARY[kind](a, b)


def _builtin(name, args):
    if name == "sum":
        _require(1 <= len(args) <= 2 and all(type(x) in (int, bool) for x in args[0]))
        _require(len(args) == 1 or type(args[1]) in (int, bool))
    elif name == "int":
        _require(len(args) == 1)
    return _CALLS[name](*args)


def _validate(expr, env):
    # Visit even the skipped arms of conditionals. A method name is accepted
    # only as a call target, and its receiver is type-checked before dispatch.
    funcs = set()
    for node in ast.walk(expr):
        _require(isinstance(node, _NODES))
        if isinstance(node, ast.Call):
            _require(not node.keywords and len(node.args) <= 8)
            f = node.func
            if isinstance(f, ast.Attribute):
                _require(any(f.attr in methods for methods in _METHODS.values()))
            else:
                _require(isinstance(f, ast.Name) and f.id in _CALLS)
            funcs.add(f)
        elif isinstance(node, (ast.Name, ast.Attribute)):
            _require(node in funcs or isinstance(node, ast.Name) and node.id in env)
        elif isinstance(node, ast.Constant):
            _size(node.value)


def _read(node, env, level=0):
    _require(level <= 20)

    def child(x):
        return _read(x, env, level + 1)

    if isinstance(node, ast.Constant):
        value = node.value
    elif isinstance(node, ast.Name):
        value = env[node.id]
    elif isinstance(node, (ast.List, ast.Tuple)):
        values = [child(x) for x in node.elts]
        value = values if isinstance(node, ast.List) else tuple(values)
    elif isinstance(node, ast.BinOp):
        value = _binary(type(node.op), child(node.left), child(node.right))
    elif isinstance(node, ast.UnaryOp):
        value = _UNARY[type(node.op)](child(node.operand))
    elif isinstance(node, ast.BoolOp):
        for operand in node.values:
            value = child(operand)
            if bool(value) == isinstance(node.op, ast.Or):
                break
    elif isinstance(node, ast.IfExp):
        value = child(node.body if child(node.test) else node.orelse)
    elif isinstance(node, ast.Compare):
        left = child(node.left)
        for operator, right in zip(node.ops, node.comparators):
            right = child(right)
            value = _COMPARE[type(operator)](left, right)
            if not value:
                break
            left = right
    elif isinstance(node, ast.Subscript):
        obj, key = child(node.value), node.slice
        if isinstance(key, ast.Slice):
            key = slice(*(child(x) if x else None for x in (key.lower, key.upper, key.step)))
        else:
            key = child(key)
        value = obj[key]
    elif isinstance(node, ast.Call):
        args = [child(a) for a in node.args]
        if isinstance(node.func, ast.Name):
            value = _builtin(node.func.id, args)
        else:
            obj = child(node.func.value)
            value = _METHODS[type(obj)][node.func.attr](obj, *args)
    else:
        raise ValueError("Unsupported operation")
    _size(value)
    return value


def _evaluate(expr, env):
    _validate(expr, env)
    return _read(expr, env)


def _statement(stmt, env):
    if isinstance(stmt, (ast.Assign, ast.AugAssign)):
        if isinstance(stmt, ast.Assign):
            _require(len(stmt.targets) == 1)
            target = stmt.targets[0]
        else:
            target = stmt.target
        _require(isinstance(target, ast.Name) and target.id not in _NAMES)
        value = _evaluate(stmt.value, env)
        if isinstance(stmt, ast.AugAssign):
            _require(type(env[target.id]) is int and type(value) is int)
            value = _binary(type(stmt.op), env[target.id], value)
            _size(value)
        env[target.id] = value
        return
    _require(isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call))
    call = stmt.value
    f = call.func
    _require(
        isinstance(f, ast.Attribute)
        and isinstance(f.value, ast.Name)
        and f.attr in _MUTATE
        and not call.keywords
        and len(call.args) <= 2
    )
    obj = env[f.value.id]
    _require(type(obj) is list)
    args = [_evaluate(x, env) for x in call.args]
    if f.attr in ("append", "insert", "extend"):
        _require(args)
        items = args[-1] if f.attr == "extend" else args[-1:]
        _require(len(obj) + len(items) <= 128 and all(type(x) in (int, bool, str) for x in items))
    _MUTATE[f.attr](obj, *args)
    for item in env.values():
        _size(item)


def solve(question: str) -> str | None:
    """Return a canonical integer or decline the whole request."""
    try:
        source, frame = _source(question)
        for token in tokenize.generate_tokens(StringIO(source).readline):
            _require(token.type != tokenize.COMMENT)
            if token.type == tokenize.NAME:
                _require(token.string.isascii())
            elif token.type == tokenize.NUMBER:
                _require(len(token.string) <= 40)
        tree = ast.parse(source)
        _require(1 <= len(tree.body) <= 8 and sum(1 for _ in ast.walk(tree)) <= 160)
        env = {}
        for stmt in tree.body[:-1]:
            _statement(stmt, env)
        last = tree.body[-1]
        _require(isinstance(last, ast.Expr))
        result = last.value
        if (
            isinstance(result, ast.Call)
            and isinstance(result.func, ast.Name)
            and result.func.id == "print"
        ):
            _require(
                len(result.args) == 1
                and not result.keywords
                and (_OUTPUT.search(frame) or re.fullmatch(r"python\s*[:?]?", frame, re.I))
                and not re.search(r"\b(?:returns?|верн[её]т)\b", frame, re.I)
            )
            result = result.args[0]
        else:
            _require(len(tree.body) == 1 and _EVAL.search(frame) and not _OUTPUT.search(frame))
        value = _evaluate(result, env)
        return str(value) if type(value) is int else None
    except (
        ValueError,
        TypeError,
        ArithmeticError,
        LookupError,
        SyntaxError,
        tokenize.TokenError,
        RecursionError,
    ):
        return None
