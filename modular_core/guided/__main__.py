"""Inspect routing without weights or generate a checked answer locally."""

import argparse
import json

from . import GuidedPipeline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--models", help="Path to local TOML configuration (Windows)")
    parser.add_argument("--writer", default="writer")
    args = parser.parse_args()
    try:
        if args.models:
            from ..runtime import LocalModels

            with LocalModels.from_toml(args.models) as pool:
                result = GuidedPipeline(pool).answer(args.question, args.writer)
        else:
            request = GuidedPipeline().inspect(args.question)
            result = dict(
                decision=request.decision,
                records=[json.loads(r) for r in request.packet.records],
                skipped=request.packet.skipped,
            )
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, RuntimeError, MemoryError, OSError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
