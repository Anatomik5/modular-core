"""Small expression interpreter. Only parsed, explicitly listed syntax can run.

Limits are conservative. Exceeding them declines the request, whereas a
defined runtime error in the supported subset is an answer in its own right.
"""

import ast
from fractions import Fraction
from io import StringIO
import math
import operator
import re
import tokenize


_INT = (1 << 256) - 1
_ITEMS, _TEXT, _TREE = 128, 512, 1024
_FUNCTIONS = frozenset(
    (
        "range",
        "list",
        "tuple",
        "bool",
        "len",
        "sum",
        "min",
        "max",
        "sorted",
        "all",
        "any",
        "abs",
        "pow",
        "round",
    )
)
_BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.LShift: operator.lshift,
    ast.RShift: operator.rshift,
    ast.BitAnd: operator.and_,
    ast.BitOr: operator.or_,
    ast.BitXor: operator.xor,
}
_UNARY = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
    ast.Not: operator.not_,
    ast.Invert: operator.invert,
}
_COMPARE = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.Gt: operator.gt,
    ast.LtE: operator.le,
    ast.GtE: operator.ge,
    ast.Is: operator.is_,
    ast.IsNot: operator.is_not,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
}
_COMMON = (
    ast.Expression,
    ast.Constant,
    ast.BinOp,
    ast.UnaryOp,
    ast.UAdd,
    ast.USub,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.Pow,
)
_PYTHON = _COMMON + (
    ast.List,
    ast.Tuple,
    ast.Dict,
    ast.Subscript,
    ast.Slice,
    ast.Load,
    ast.Name,
    ast.Call,
    ast.keyword,
    ast.IfExp,
    ast.Compare,
    ast.BoolOp,
    ast.And,
    ast.Or,
    *_BINARY,
    *_UNARY,
    *_COMPARE,
)
_SEQUENCE = (str, list, tuple)
_ERRORS = {
    ZeroDivisionError: ("The divisor is zero.", "Делитель равен нулю."),
    IndexError: ("The index is outside the sequence.", "Индекс за границами последовательности."),
    KeyError: ("The key is missing.", "Такого ключа нет в словаре."),
    TypeError: ("Invalid operand or argument type.", "Неподходящий тип операнда или аргумента."),
    ValueError: ("Invalid argument value.", "Некорректное значение аргумента."),
}


class _Unsupported(Exception):
    pass


def _require(ok):
    if not ok:
        raise _Unsupported


def _parse(source, exact):
    if exact:
        _require(re.fullmatch(r"[0-9.+*/()^ \t-]+", source))
        source = source.replace("^", "**")
    # Bound numeric tokens before the parser constructs literal integers.
    for token in tokenize.generate_tokens(StringIO(source).readline):
        _require(token.type != tokenize.COMMENT)
        if token.type == tokenize.NUMBER:
            digits = token.string.replace("_", "").lower()
            if exact:
                _require(len(digits.replace(".", "")) <= 77 and len(digits.partition(".")[2]) <= 76)
            elif digits[:2] in ("0x", "0o", "0b"):
                _require(len(digits[2:]) <= {"0x": 64, "0o": 85, "0b": 256}[digits[:2]])
            else:
                _require(len(digits) <= 77)
    root = ast.parse(source, mode="eval")
    functions = set()
    for count, node in enumerate(ast.walk(root), 1):
        _require(count <= 192 and isinstance(node, _COMMON if exact else _PYTHON))
        if isinstance(node, ast.Call):
            _require(isinstance(node.func, ast.Name) and node.func.id in _FUNCTIONS)
            _require(
                not node.keywords
                or (
                    node.func.id == "sorted"
                    and len(node.keywords) == 1
                    and node.keywords[0].arg == "reverse"
                )
            )
            functions.add(node.func)
        elif isinstance(node, ast.Name):
            _require(node in functions)
        elif isinstance(node, ast.Dict):
            _require(None not in node.keys)
        elif isinstance(node, ast.Compare):
            left = node.left
            for op, right in zip(node.ops, node.comparators):
                if isinstance(op, (ast.Is, ast.IsNot)):
                    # Identity of other literals can depend on compiler interning.
                    _require(
                        any(
                            isinstance(x, ast.Constant)
                            and (x.value is None or type(x.value) is bool)
                            for x in (left, right)
                        )
                    )
                left = right
        elif isinstance(node, ast.Constant):
            if exact:
                _require(type(node.value) in (int, float))
            _size(node.value)
    return source, root.body


def _size(value):
    """Bound expanded trees, counting shared subtrees again on every occurrence."""
    if isinstance(value, (list, tuple, dict)):
        _require(len(value) <= _ITEMS)
        size = 2
        items = value.items() if isinstance(value, dict) else value
        for item in items:
            size += _size(item) + 2
            _require(size <= _TREE)
        return size
    if isinstance(value, str):
        _require(len(value) <= _TEXT)
    elif isinstance(value, int):
        _require(abs(value) <= _INT)
    elif isinstance(value, float):
        _require(math.isfinite(value))
    elif isinstance(value, range):
        _require(len(value) <= _ITEMS)
        return 10 + sum(_size(x) for x in (value.start, value.stop, value.step))
    elif not isinstance(value, Fraction):
        _require(value is None)
    size = len(repr(value))
    _require(size <= _TREE)
    return size


def _mul(a, b):
    _require(not b or abs(a) <= _INT // abs(b))
    return a * b


def _add(a, b):
    _require(a <= _INT - b if b >= 0 else a >= -_INT - b)
    return a + b


def _power(a, b):
    _require(0 <= b <= 256)
    result = 1
    while b:
        if b & 1:
            result = _mul(result, a)
        b >>= 1
        if b:
            a = _mul(a, a)
    return result


def _fraction(op, a, b):
    x, y = a.numerator, a.denominator
    p, q = b.numerator, b.denominator
    if op == ast.Pow:
        _require(q == 1)
        if p < 0:
            x, y, p = y, x, -p
        return Fraction(_power(x, p), _power(y, p))
    if op in (ast.Add, ast.Sub):
        return Fraction(_add(_mul(x, q), _mul(y, p if op == ast.Add else -p)), _mul(y, q))
    if op == ast.Div:
        p, q = q, p
    return Fraction(_mul(x, p), _mul(y, q))


def _binary(op, a, b):
    if op == ast.Mod and isinstance(a, str):
        raise _Unsupported  # No format strings.
    if op == ast.Mult and isinstance(b, _SEQUENCE):
        a, b = b, a
    if op == ast.Mult and isinstance(a, _SEQUENCE) and isinstance(b, int):
        _require(abs(b) <= _TEXT)
        _require(len(a) * max(b, 0) <= (_TEXT if isinstance(a, str) else _ITEMS))
        _require((_size(a) - 2) * max(b, 0) <= _TREE - 2)
    if op == ast.Add and isinstance(a, _SEQUENCE) and type(a) is type(b):
        _require(len(a) + len(b) <= (_TEXT if isinstance(a, str) else _ITEMS))
        _require(_size(a) + _size(b) <= _TREE + 2)
    if op == ast.Pow and isinstance(b, (int, float)):
        _require(abs(b) <= 256)
        if isinstance(a, (int, float)) and a < 0 and isinstance(b, float):
            _require(b.is_integer())
    if isinstance(a, int) and isinstance(b, int):
        if op == ast.Mult:
            return _mul(a, b)
        if op in (ast.Add, ast.Sub):
            return _add(a, b if op == ast.Add else -b)
        if op == ast.Pow and b >= 0:
            return _power(a, b)
        if op in (ast.LShift, ast.RShift):
            _require(b <= 256 and (op != ast.LShift or a.bit_length() + b <= 256))
    if op == ast.BitOr and isinstance(a, dict) and isinstance(b, dict):
        raise _Unsupported
    return _BINARY[op](a, b)


def _builtin(name, args, kwargs):
    if name == "range":
        # range itself has constant storage. Check its length before iteration.
        value = range(*args)
        _require(len(value) <= _ITEMS)
        return value
    if name in ("list", "tuple", "sorted") and args:
        _require(len(args[0]) <= _ITEMS)
    if name == "pow":
        _require(len(args) == 2)
        return _binary(ast.Pow, *args)
    if name == "sum" and 1 <= len(args) <= 2:
        total = args[1] if len(args) == 2 else 0
        _require(isinstance(total, (int, float)))
        for item in args[0]:
            if not isinstance(item, int) or not isinstance(total, int):
                break
            total = _add(total, item)
    if name == "round" and len(args) == 2 and isinstance(args[1], int):
        _require(abs(args[1]) <= 76)
    functions = {
        "list": list,
        "tuple": tuple,
        "bool": bool,
        "len": len,
        "sum": sum,
        "min": min,
        "max": max,
        "sorted": sorted,
        "all": all,
        "any": any,
        "abs": abs,
        "round": round,
    }
    return functions[name](*args, **kwargs)


def _clip(text, n):
    return text if len(text) <= n else text[: n - 1] + "…"


def _display(value):
    return str(value) if isinstance(value, Fraction) else repr(value)


class _Reader:
    def __init__(self, source, exact, russian):
        self.source, self.exact, self.ru = source, exact, russian
        self.steps = []
        self.current = ""

    def text(self, node):
        return _clip(ast.get_source_segment(self.source, node) or "", 52)

    def read(self, node, depth=0):
        _require(depth <= 24)
        if isinstance(node, ast.Constant):
            return Fraction(ast.get_source_segment(self.source, node)) if self.exact else node.value

        def get(child):
            return self.read(child, depth + 1)

        label = self.text(node)
        if isinstance(node, ast.BinOp):
            a, b = get(node.left), get(node.right)
            self.current = label
            result = (_fraction if self.exact else _binary)(type(node.op), a, b)
        elif isinstance(node, ast.UnaryOp):
            a = get(node.operand)
            self.current = label
            result = _UNARY[type(node.op)](a)
            if isinstance(node.operand, ast.Constant) and isinstance(node.op, (ast.USub, ast.UAdd)):
                _size(result)
                return result
        elif isinstance(node, ast.BoolOp):
            for index, item in enumerate(node.values):
                result = get(item)
                if index + 1 < len(node.values) and bool(result) == isinstance(node.op, ast.Or):
                    if self.ru:
                        label = (
                            "or возвращает первое истинное"
                            if result
                            else "and возвращает первое ложное"
                        )
                    else:
                        label = (
                            "Short-circuit on first truthy"
                            if result
                            else "Short-circuit on first falsy"
                        )
                    label += " (" + self.text(item) + ")"
                    break
        elif isinstance(node, ast.IfExp):
            branch = node.body if get(node.test) else node.orelse
            result = get(branch)
            label = ("Выбрана ветвь " if self.ru else "Selected branch ") + self.text(branch)
        elif isinstance(node, ast.Compare):
            a = get(node.left)
            for index, (op, right) in enumerate(zip(node.ops, node.comparators), 1):
                b = get(right)
                self.current = label
                result = _COMPARE[type(op)](a, b)
                if not result:
                    if index < len(node.ops):
                        label = (
                            f"Остановка на сравнении №{index}"
                            if self.ru
                            else f"Stop at comparison #{index}"
                        )
                    break
                a = b
        elif isinstance(node, ast.Call):
            args = [get(arg) for arg in node.args]
            kwargs = {kw.arg: get(kw.value) for kw in node.keywords}
            self.current = label
            result = _builtin(node.func.id, args, kwargs)
        elif isinstance(node, ast.Subscript):
            base = get(node.value)
            if isinstance(node.slice, ast.Slice):
                s = node.slice
                key = slice(
                    *(get(x) if x is not None else None for x in (s.lower, s.upper, s.step))
                )
                label = ("Срез " if self.ru else "Slice ") + label
                self.current = label
                if isinstance(base, range):
                    start, stop, step = key.indices(len(base))
                    _mul(base.step, step)
                    for i in (start, stop):
                        _add(base.start, _mul(i, base.step))
            else:
                key = get(node.slice)
                label = ("Индекс " if self.ru else "Lookup ") + label
            self.current = label
            result = base[key]
        elif isinstance(node, (ast.List, ast.Tuple, ast.Dict)):
            self.current = label
            if isinstance(node, ast.Dict):
                _require(len(node.keys) <= _ITEMS)
                result = {}
                for k, v in zip(node.keys, node.values):
                    key, value = get(k), get(v)
                    self.current = label
                    result[key] = value
            else:
                _require(len(node.elts) <= _ITEMS)
                result = [get(x) for x in node.elts]
                if isinstance(node, ast.Tuple):
                    result = tuple(result)
            _size(result)
            return result
        else:
            raise _Unsupported
        _size(result)
        self.steps.append(label + " = " + _clip(_display(result), 38))
        return result

    def reason(self, final):
        for step in reversed(self.steps):
            if step != final and len(step) + len(final) + 3 <= 220:
                final = step + " → " + final
            else:
                break
        return _clip(final, 220)


def inspect_expression(source: str, dialect: str, russian: bool = False) -> dict | None:
    """Return value and short localized trace, or decline unsupported requests."""
    if (
        type(source) is not str
        or not 0 < len(source) <= _TEXT
        or type(dialect) is not str
        or dialect not in ("python", "math")
        or type(russian) is not bool
    ):
        return None
    exact = dialect == "math"
    try:
        source = source.strip()
        if not source or "\n" in source or "\r" in source or "\0" in source:
            return None
        source, root = _parse(source, exact)
        reader = _Reader(source, exact, russian)
        try:
            value = _display(reader.read(root))
        except tuple(_ERRORS) as error:
            message = _ERRORS[type(error)][russian]
            return {
                "value": type(error).__name__,
                "reason": reader.reason(reader.current + " — " + message),
            }
        _require(len(value) <= _TEXT)
        if reader.steps and not isinstance(root, (ast.Tuple, ast.Dict, ast.List)):
            final = reader.steps.pop()
        else:
            final = _clip(value, 100)
        if exact:
            final = ("Точно " if russian else "Exact ") + final
        else:
            final = ("Результат " if russian else "Result ") + final
        return {"value": value, "reason": reader.reason(final)}
    except (
        _Unsupported,
        SyntaxError,
        tokenize.TokenError,
        UnicodeError,
        OverflowError,
        RecursionError,
        ValueError,
    ):
        return None
