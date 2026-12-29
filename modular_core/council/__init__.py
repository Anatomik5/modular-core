"""Solve independently, compare, and call another model only on disagreement.

Members never see each other's answers. A wrong hint therefore cannot spoil a
correct solution, and agreement remains independent evidence.
"""

from dataclasses import dataclass

from . import sandbox
from .values import canon, final, same

__all__ = ["Council", "Step", "Vote", "default_plan", "tally", "vote"]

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
SYSTEMS = {"reason": REASON, "code": CODE}
CAPS = {"reason": 2048, "code": 1536}


@dataclass(frozen=True, slots=True)
class Step:
    """One independent attempt. Steps in the same stage share one decision point."""

    alias: str
    method: str
    stage: int = 0
    seed: int = 36
    temperature: float = 0

    def __post_init__(self):
        if self.method not in SYSTEMS or type(self.stage) is not int or self.stage < 0:
            raise ValueError("Expected method reason or code and a stage number")


@dataclass(frozen=True, slots=True)
class Vote:
    alias: str
    method: str
    value: str | None
    status: str


def default_plan(first, second):
    """Two methods from one model, then two from an unrelated one if they disagree."""
    return (
        Step(first, "reason", 0),
        Step(first, "code", 0),
        Step(second, "reason", 1),
        Step(second, "code", 1),
    )


def vote(step, reply):
    """Turn a raw completion into a comparable value. Truncated text never votes."""
    if reply["stop"] != "eos":
        return Vote(step.alias, step.method, None, "limit")
    if step.method == "reason":
        value = final(reply["text"])
        return Vote(step.alias, step.method, value, "ok" if value else "no_answer")
    source = sandbox.extract(reply["text"])
    if source is None:
        return Vote(step.alias, step.method, None, "no_code")
    output, status = sandbox.run(source)
    value = canon(output.splitlines()[-1]) if output else None
    if value in ("none", "null", "nan", "[]", "()", "{}", "set()"):
        return Vote(step.alias, step.method, None, "no_solution")
    return Vote(step.alias, step.method, value, status)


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
    """Follow a fixed plan. Stop after the first stage where `quorum` attempts agree."""

    def __init__(self, models, plan, *, quorum=2):
        self.models = models
        self.plan = tuple(plan)
        if not self.plan or type(quorum) is not int or quorum < 1:
            raise ValueError("Expected a non-empty plan and a positive quorum")
        self.quorum = quorum

    def solve(self, text):
        votes = []
        for stage in sorted({s.stage for s in self.plan}):
            for step in (s for s in self.plan if s.stage == stage):
                try:
                    reply = self.models.complete(
                        step.alias,
                        SYSTEMS[step.method],
                        text,
                        max_tokens=CAPS[step.method],
                        temperature=step.temperature,
                        seed=step.seed,
                    )
                except (OSError, RuntimeError, MemoryError) as exc:
                    votes.append(Vote(step.alias, step.method, None, type(exc).__name__))
                    continue
                votes.append(vote(step, reply))
            value, support = tally(votes)
            if support >= self.quorum:
                break
        return dict(
            answer=value, support=support, agreed=support >= self.quorum, votes=tuple(votes)
        )
