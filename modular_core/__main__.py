"""Ask local models to solve one question independently and compare their answers."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from . import Council, LocalModels, default_plan, exact


def main(argv=None):
    parser = argparse.ArgumentParser(prog="modular-core", description=__doc__)
    parser.add_argument("question", help="A question with one short, checkable answer")
    parser.add_argument("--models", type=Path, help="Local TOML configuration")
    parser.add_argument("--first", default="first", help="Alias of the model that always works")
    parser.add_argument("--second", help="Alias of a model called if the first stays undecided")
    parser.add_argument("--quick", action="store_true", help="Skip the slow thinking stage")
    parser.add_argument("--no-exact", action="store_true", help="Disable exact calculators")
    args = parser.parse_args(argv)
    solvers = {} if args.no_exact else exact.SOLVERS
    try:
        if args.models:
            plan = default_plan(args.first, args.second, think=not args.quick)
            with LocalModels.from_toml(args.models) as models:
                result = Council(models, plan, solvers=solvers).solve(args.question)
        else:
            result = Council(None, (), solvers=solvers).solve(args.question)
            if result["answer"] is None:
                parser.error("No exact calculator recognizes this question. Pass --models.")
    except (ValueError, RuntimeError, MemoryError, OSError) as exc:
        parser.error(str(exc))
    result["votes"] = [asdict(v) for v in result["votes"]]
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
