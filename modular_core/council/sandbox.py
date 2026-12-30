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
