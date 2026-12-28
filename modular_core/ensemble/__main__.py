"""Inspect dispatch without weights, or consult one shared local model pool."""

import argparse
from dataclasses import asdict
import json

from . import Ensemble, defaults


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--models", help="Local configuration file (Windows)")
    parser.add_argument("--writer", default="writer")
    parser.add_argument("--reasoner", default="reasoner")
    parser.add_argument("--coder", default="coder")
    parser.add_argument("--budget", type=int, choices=(0, 1, 2), default=1)
    args = parser.parse_args()
    try:
        specialists = defaults(args.reasoner, args.coder)
        if args.models:
            from ..runtime import LocalModels

            with LocalModels.from_toml(args.models) as pool:
                app = Ensemble(pool, specialists=specialists, budget=args.budget)
                result = app.answer(args.question, args.writer)
        else:
            app = Ensemble(specialists=specialists, budget=args.budget)
            req = app.inspect(args.question)
            result = dict(
                jobs=[asdict(j) for j in app.plan(args.question)],
                records=[json.loads(r) for r in req.packet.records],
                skipped=req.packet.skipped,
            )
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, RuntimeError, MemoryError, OSError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
