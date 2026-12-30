"""Solve independently, compare, and call another model only on disagreement.

Members never see each other's answers. A wrong hint therefore cannot spoil a
correct solution, and agreement remains independent evidence.
"""

from collections.abc import Callable
from dataclasses import dataclass
import time

from . import sandbox
from .values import canon, final, same

__all__ = [
    "METHODS",
    "Council",
    "Method",
    "Step",
    "Vote",
    "default_plan",
    "parse_plan",
    "tally",
    "vote",
]

REASON = (
    "Solve the problem carefully, step by step but concisely. Check every condition in the "
    "question. Write in the language of the question. End with exactly one line:\n"
    "ANSWER: <only the final value, without explanation>"
)
CODE = (
    "Write one short Python 3 program that computes the answer to the question by direct "
    "calculation or by checking all possibilities. Encode every condition from the question. "
    "Print only the final value, in the form and language the question asks for. If it is not a "
    "calculation, print the answer you conclude. Allowed modules: "
    + ", ".join(sorted(sandbox.MODULES))
    + ". No files, network or input. If the question gives a Python program, run its logic "
    "instead of guessing. Reply with a single ```python code block and nothing else."
)


@dataclass(frozen=True, slots=True)
class Method:
    """How to ask for one attempt and how to read it.

    `read` maps complete reply text to (comparable value or None, status).
    """

    system: str
    cap: int
    read: Callable[[str], tuple[str | None, str]]
    thinking: bool = False


def _reasoned(text):
    value = final(text)
    return value, "ok" if value else "no_answer"


def _computed(text):
    source = sandbox.extract(text)
    if source is None:
        return None, "no_code"
    output, status = sandbox.run(source)
    value = canon(output.splitlines()[-1]) if output else None
    if value in ("none", "null", "nan", "[]", "()", "{}", "set()"):
        return None, "no_solution"
    return value, status


# Add an entry to teach every model a new way of solving.
METHODS = {
    "reason": Method(REASON, 2048, _reasoned),
    "code": Method(CODE, 1536, _computed),
    "think": Method(REASON, 6144, _reasoned, thinking=True),
}


@dataclass(frozen=True, slots=True)
class Step:
    """One independent attempt. Steps in the same stage share one decision point."""

    alias: str
    method: str
    stage: int = 0
    seed: int = 36
    temperature: float = 0

    def __post_init__(self):
        if self.method not in METHODS or type(self.stage) is not int or self.stage < 0:
            raise ValueError(f"Expected a method from {sorted(METHODS)} and a stage number")


@dataclass(frozen=True, slots=True)
class Vote:
    alias: str
    method: str
    value: str | None
    status: str
    text: str = ""


def parse_plan(stages):
    """Read [["alias:method", ...], ...]. Each inner list is one stage."""
    steps = []
    for number, stage in enumerate(stages):
        for entry in stage:
            alias, _, method = entry.partition(":")
            steps.append(Step(alias, method, number))
    return tuple(steps)


def default_plan(first, second=None, *, think=True):
    """Two methods from one model, then its slow thinking mode, then an unrelated model."""
    stages = [[f"{first}:code", f"{first}:reason"]]
    if think:
        stages.append([f"{first}:think"])
    if second:
        stages.append([f"{second}:code", f"{second}:reason"])
    return parse_plan(stages)


def vote(step, reply):
    """Turn a raw completion into a comparable value. Truncated text never votes."""
    if reply["stop"] != "eos":
        return Vote(step.alias, step.method, None, "limit")
    return Vote(step.alias, step.method, *METHODS[step.method].read(reply["text"]), reply["text"])


def tally(votes):
    """Return (value, supporters). Ties go to the group containing the earliest vote."""
    groups = []
    for v in votes:
        if v.value is None:
            continue
        for group in groups:
            if same(group[0].value, v.value):
                group.append(v)
                break
        else:
            groups.append([v])
    if not groups:
        return None, 0
    best = max(groups, key=len)
    return best[0].value, len(best)


class Council:
    """Follow a fixed plan. Stop after the first stage where `quorum` attempts agree.

    `solvers` maps names to functions from question text to an answer or None. They are
    trusted: the first one that recognizes the question answers it without any model.
    """

    def __init__(self, models, plan, *, quorum=2, solvers=None, on_event=None):
        self.models = models
        self.plan = tuple(plan)
        self.solvers = dict(solvers or {})
        if not (self.plan or self.solvers) or type(quorum) is not int or quorum < 1:
            raise ValueError("Expected a plan or solvers, and a positive quorum")
        self.quorum = quorum
        self.on_event = on_event or (lambda **event: None)

    def solve(self, text):
        for name, solver in self.solvers.items():
            if (value := solver(text)) is not None:
                votes = (Vote(name, "exact", value, "ok"),)
                return dict(answer=value, support=1, agreed=True, votes=votes)
        votes, value, support = [], None, 0
        for stage in sorted({s.stage for s in self.plan}):
            for step in (s for s in self.plan if s.stage == stage):
                votes.append(self._attempt(step, text))
            value, support = tally(votes)
            if support >= self.quorum:
                break
        return dict(
            answer=value, support=support, agreed=support >= self.quorum, votes=tuple(votes)
        )

    def _attempt(self, step, text):
        self.on_event(event="start", alias=step.alias, method=step.method)
        started = time.monotonic()
        result = self._ask(step, text)
        self.on_event(
            event="done",
            alias=step.alias,
            method=step.method,
            value=result.value,
            status=result.status,
            seconds=round(time.monotonic() - started, 1),
        )
        return result

    def _ask(self, step, text):
        method = METHODS[step.method]
        try:
            reply = self.models.complete(
                step.alias,
                method.system,
                text,
                max_tokens=method.cap,
                temperature=step.temperature,
                seed=step.seed,
                thinking=method.thinking,
            )
        except (OSError, RuntimeError, MemoryError) as exc:
            return Vote(step.alias, step.method, None, type(exc).__name__)
        return vote(step, reply)
