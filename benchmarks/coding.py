"""Quick check of coding models on the 20 functions of trial 07, which are open since its report.

python -m benchmarks.coding run --server S four=a.gguf coder=b.gguf ...
python -m benchmarks.coding report four coder ...
"""

import argparse

from modular_core.writing import compose

from . import council
from .trial07 import Recorder, batch, compare, grade


def arms(aliases):
    """The first model is the one in use. Others write, or only repair what it wrote."""
    first, *others = aliases
    yield f"{first} writes", dict(writer=first)
    yield f"{first} writes, repairs", dict(writer=first, examples=True)
    for other in others:
        yield f"{other} writes", dict(writer=other)
        yield f"{other} writes, repairs", dict(writer=other, examples=True)
        yield f"{first} writes, {other} repairs", dict(writer=first, repairer=other, examples=True)
        yield f"{other} writes, {first} repairs", dict(writer=other, repairer=first, examples=True)


def recorder():
    made = Recorder("coding")
    made.replies |= Recorder("long_final").replies
    return made


def functions():
    return [t for t in council.tasks("study07/long_final") if t["group"] == "function"]


def run(server, models):
    while True:
        made = recorder()
        for task in functions():
            for _, options in arms(models):
                compose(made, task["question"], **options)
        if not made.missing:
            return
        for alias, jobs in made.missing.items():
            batch("coding", server, models[alias], list(jobs.values()))


def report(aliases):
    made, items, grades = recorder(), functions(), {}
    for name, options in arms(aliases):
        results = {t["id"]: compose(made, t["question"], **options) for t in items}
        if made.missing:
            print(f"{name}: incomplete")
            made.missing.clear()
            continue
        good = {t["id"]: grade(t, results[t["id"]]["answer"] or "") is None for t in items}
        grades[name] = good
        passed = [i for i, r in results.items() if r.get("examples_pass")]
        print(f"{name:34}{sum(good.values())}/{len(items)}  "
              f"examples pass: {sum(good[i] for i in passed)}/{len(passed)} correct")
    for name in list(grades)[1:]:
        compare(f"{name} vs {aliases[0]} writes", grades[name], grades[f"{aliases[0]} writes"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "report"])
    parser.add_argument("models", nargs="+", help="alias=path.gguf, or aliases for the report")
    parser.add_argument("--server")
    args = parser.parse_args()
    if args.action == "run":
        run(args.server, dict(m.split("=", 1) for m in args.models))
    else:
        report([m.split("=")[0] for m in args.models])
