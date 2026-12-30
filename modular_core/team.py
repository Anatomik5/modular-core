"""Read the [council] table: who works, in which order and for how long."""

from dataclasses import dataclass, field
from pathlib import Path
import tomllib

from .council import Step, default_plan, parse_plan

KINDS = ("compute", "code", "logic", "fact", "text", "program")


@dataclass(frozen=True)
class Team:
    plan: tuple[Step, ...]
    writer: str
    sorter: str
    reviewer: str | None = None
    coder: str | None = None
    run_examples: bool = False
    routes: dict[str, tuple[Step, ...]] = field(default_factory=dict)
    quorum: int = 2
    minutes: float = 0  # 0 means no limit.
    journal: Path | None = None

    def plan_for(self, kind, *, think=True):
        plan = self.routes.get(kind, self.plan)
        return plan if think else tuple(s for s in plan if s.method != "think")


def _stages(name, value, aliases):
    valid = isinstance(value, list) and value and all(isinstance(s, list) and s for s in value)
    if not valid or not all(isinstance(e, str) for s in value for e in s):
        raise ValueError(f'Expected {name} like [["first:code", "first:reason"], ["first:think"]]')
    plan = parse_plan(value)
    for step in plan:
        if step.alias not in aliases:
            raise ValueError(f"Unknown model {step.alias!r} in {name}")
    return plan


def load(path):
    """Every entry is optional. Without the table the first two models form the team."""
    path = Path(path).resolve()
    with path.open("rb") as file:
        config = tomllib.load(file)
    aliases = list(config.get("models", {}))
    table = config.get("council", {})
    known = {"stages", "routes", "quorum", "minutes", "journal"}
    known |= {"writer", "reviewer", "coder", "run_examples", "sorter"}
    if not aliases or not isinstance(table, dict) or not set(table) <= known:
        raise ValueError(f"Expected [models] and only {sorted(known)} in [council]")

    def alias(name, default):
        value = table.get(name, default)
        if value is not None and value not in aliases:
            raise ValueError(f"Unknown model {value!r} in {name}")
        return value

    routes = table.get("routes", {})
    if not isinstance(routes, dict) or not set(routes) <= set(KINDS[:4]):
        raise ValueError(f"Expected routes for {', '.join(KINDS[:4])}")
    quorum, minutes = table.get("quorum", 2), table.get("minutes", 0)
    if type(quorum) is not int or quorum < 1:
        raise ValueError("Expected a positive quorum")
    if type(minutes) not in (int, float) or not 0 <= minutes <= 10**5:
        raise ValueError("Expected minutes of zero or more")
    if type(run_examples := table.get("run_examples", False)) is not bool:
        raise ValueError("Expected run_examples to be true or false")
    journal = table.get("journal")
    if journal is not None and (not isinstance(journal, str) or not journal.strip()):
        raise ValueError("Expected journal to be a file name")
    return Team(
        plan=(
            _stages("stages", table["stages"], aliases)
            if "stages" in table
            else default_plan(aliases[0], aliases[1] if len(aliases) > 1 else None)
        ),
        writer=alias("writer", aliases[0]),
        reviewer=alias("reviewer", None),
        coder=alias("coder", None),
        run_examples=run_examples,
        sorter=alias("sorter", aliases[0]),
        routes={k: _stages(f"routes.{k}", v, aliases) for k, v in routes.items()},
        quorum=quorum,
        minutes=minutes,
        journal=path.parent / journal if journal else None,
    )
