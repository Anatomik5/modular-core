import argparse
import json
from .pipeline import Pipeline


def main():
    parser = argparse.ArgumentParser(
        description="Inspect a local request or generate a short reply."
    )
    parser.add_argument("question")
    parser.add_argument("--models", help="Path to local TOML configuration (Windows)")
    parser.add_argument("--writer", default="writer")
    parser.add_argument("--planner", help="Optional planner alias")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plain", action="store_true", help="Disable built-in specialists")
    mode.add_argument(
        "--specialists", action="store_true", help="Add units, percentages and intervals"
    )
    args = parser.parse_args()

    def make_app(pool=None):
        app = Pipeline(pool, planner=args.planner, tools=not args.plain)
        if args.specialists:
            from .experts.specialists import install

            install(app.hub)
        return app

    try:
        if args.models:
            from .runtime import LocalModels

            with LocalModels.from_toml(args.models) as pool:
                result = make_app(pool).answer(args.question, args.writer)
        else:
            if args.planner:
                parser.error("--planner requires --models")
            request = make_app().inspect(args.question)
            packet = request.packet
            result = dict(
                decision=request.decision,
                records=[json.loads(r) for r in packet.records],
                skipped=packet.skipped,
            )
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, RuntimeError, MemoryError, OSError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
