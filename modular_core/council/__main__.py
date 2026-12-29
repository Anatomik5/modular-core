"""Ask local models to solve one question independently and compare their answers."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from ..runtime.gguf import LocalModels
from . import Council, default_plan


def main():
    parser = argparse.ArgumentParser(prog="python -m modular_core.council", description=__doc__)
    parser.add_argument("text", help="A question with one short, checkable answer")
    parser.add_argument("--models", type=Path, required=True, help="Local TOML configuration")
    parser.add_argument("--first", default="writer", help="Model that always works")
    parser.add_argument("--second", default="second", help="Model called on disagreement")
    args = parser.parse_args()
    with LocalModels.from_toml(args.models) as models:
        result = Council(models, default_plan(args.first, args.second)).solve(args.text)
    result["votes"] = [asdict(v) for v in result["votes"]]
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
