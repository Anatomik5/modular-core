"""Run short model-written calculations in a separate, restricted interpreter.

The syntax filter and process limits contain mistakes, not a determined attacker.
Do not use this as a security boundary for untrusted users.
"""

import ast
import os
import re
import subprocess
import sys
import tempfile

MODULES = frozenset(
    "math cmath itertools functools collections fractions decimal datetime calendar "
    "statistics heapq bisect random re copy time".split()
)
# Harmless modules that a finished program may use besides those offered for calculations.
LIBRARY = MODULES | frozenset(
    "typing string operator dataclasses enum abc numbers textwrap unicodedata".split()
)
_BANNED = frozenset(
    "open exec eval compile input breakpoint help exit quit globals locals vars dir "
    "getattr setattr delattr memoryview".split()
)
_BLOCK = re.compile(r"```[ \t]*(?:python3?|py)?[ \t]*\r?\n(.*?)```", re.S | re.I)
_SOURCE_LIMIT = 8192
_OUTPUT_LIMIT = 4096
MEMORY = 512 * 1024**2


def extract(text):
    """Return the last fenced program, or None."""
    blocks = _BLOCK.findall(text)
    return blocks[-1].strip() if blocks else None


def _safe_name(name, modules):
    # Standard modules re-export others (statistics.sys), so names count too.
    return not name.startswith("_") and (name in modules or name not in sys.stdlib_module_names)


def check(source, modules=MODULES):
    """Return a refusal reason, or None if the program may run."""
    if len(source.encode()) > _SOURCE_LIMIT:
        return "too_long"
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return "syntax"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(a.name not in modules for a in node.names):
                return "import"
        elif isinstance(node, ast.ImportFrom):
            if node.level or node.module not in modules:
                return "import"
            if any(not _safe_name(a.name, modules) for a in node.names):
                return "import"
        elif isinstance(node, ast.Attribute) and not _safe_name(node.attr, modules):
            return "attribute"
        elif isinstance(node, ast.Name) and (
            node.id in _BANNED or (node.id.startswith("__") and node.id != "__name__")
        ):
            return "name"
    return None


def _limits(seconds):
    if os.name != "posix":
        return None

    def apply():
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds))
        resource.setrlimit(resource.RLIMIT_FSIZE, (_OUTPUT_LIMIT * 16,) * 2)
        try:
            resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
        except (ValueError, OSError):  # Not enforced on macOS.
            pass

    return apply


def run(source, seconds=10):
    """Execute a program that prints its result. Returns (stdout or None, status)."""
    if reason := check(source):
        return None, reason
    return _execute(source, seconds)


def failures(source, asserts, seconds=10):
    """Run `assert call == expected` lines against a program. Return a list of remarks.

    None means nothing could be checked. Other statements among the lines are ignored.
    """
    try:
        tree = ast.parse(asserts)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    pairs = [
        (ast.unparse(node.test.left), ast.unparse(node.test.comparators[0]))
        for node in tree.body
        if isinstance(node, ast.Assert)
        and isinstance(node.test, ast.Compare)
        and len(node.test.ops) == 1
        and isinstance(node.test.ops[0], (ast.Eq, ast.Is))
    ][:12]
    if not pairs or check("\n".join(f"{a}\n{b}" for a, b in pairs), LIBRARY):
        return None
    if reason := check(source, LIBRARY):
        return None if reason != "syntax" else ["The program has a syntax error."]
    tests = [
        f"try:\n _got = {call}\n _ok = _got == {expected}\n"
        f"except Exception as _error:\n _got, _ok = _error, False\n"
        f"print('_check', {number}, int(_ok), repr(_got)[:200])"
        for number, (call, expected) in enumerate(pairs)
    ]
    output, status = _execute("\n".join([source, *tests]), seconds)
    if output is None:
        return [f"Running the examples from the request failed: {status}."]
    remarks = []
    for line in output.splitlines():
        mark, _, rest = line.partition(" ")
        if mark == "_check":
            number, ok, got = rest.split(" ", 2)
            if ok == "0":
                call, expected = pairs[int(number)]
                remarks.append(f"{call} must give {expected}, but the program gives {got}")
    return remarks


def _execute(source, seconds):
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryFile() as out:
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ}
        try:
            done = subprocess.run(
                [sys.executable, "-I", "-S", "-B", "-X", "utf8", "-c", source],
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=subprocess.DEVNULL,
                cwd=folder,
                env=env,
                timeout=seconds,
                preexec_fn=_limits(seconds),
            )
        except subprocess.TimeoutExpired:
            return None, "timeout"
        out.seek(0)
        raw = out.read(_OUTPUT_LIMIT + 1)
    if done.returncode:
        return None, "error"
    if len(raw) > _OUTPUT_LIMIT:
        return None, "output"
    text = raw.decode("utf-8", "replace").strip()
    return (text, "ok") if text else (None, "empty")
