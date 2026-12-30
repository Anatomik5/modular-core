"""Let several local models work on one question, or serve them as one local model."""

import argparse
import json
from pathlib import Path
import sys

from . import exact, team
from .assistant import Assistant, _russian, describe, render
from .council import Council
from .runtime import LocalModels


def main(argv=None):
    # Windows picks a legacy encoding for redirected output, which cannot hold Russian.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="modular-core", description=__doc__)
    parser.add_argument("question", nargs="?")
    parser.add_argument("--models", type=Path, help="Local TOML configuration")
    parser.add_argument("--kind", choices=team.KINDS, help="Skip the automatic choice of kind")
    parser.add_argument("--quick", action="store_true", help="Skip the slow thinking attempts")
    parser.add_argument("--no-exact", action="store_true", help="Disable exact calculators")
    parser.add_argument("--json", action="store_true", help="Print every attempt")
    parser.add_argument("--serve", action="store_true", help="Serve chat programs on this computer")
    parser.add_argument("--check", action="store_true", help="Try every model once and exit")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args(argv)
    if bool(args.question) + args.serve + args.check != 1:
        parser.error("Expected a question, --serve or --check")
    if (args.serve or args.check) and not args.models:
        parser.error("--serve and --check require --models")
    solvers = {} if args.no_exact else exact.SOLVERS
    russian = _russian(args.question or "")
    try:
        if not args.models:
            if not solvers:
                parser.error("Pass --models")
            result = Council(None, (), solvers=solvers).solve(args.question)
            if result["answer"] is None:
                parser.error("No exact calculator recognizes this question. Pass --models.")
            result.update(kind="exact")
        else:
            members = team.load(args.models)
            with LocalModels.from_toml(args.models) as models:
                if args.check:
                    sys.exit(check(models))
                assistant = Assistant(models, members, solvers=solvers)
                if args.serve:
                    return serve(assistant, args.port)
                result = assistant.answer(
                    args.question,
                    kind=args.kind,
                    think=not args.quick,
                    on_event=lambda **e: print(describe(e, russian), file=sys.stderr, flush=True),
                )
    except KeyboardInterrupt:
        saved = args.models and members.journal
        if russian:
            note = "Прервано." + (" Готовые попытки сохранены, повторите команду." if saved else "")
        else:
            note = "Stopped." + (
                " Finished attempts are saved, repeat the command." if saved else ""
            )
        print(note, file=sys.stderr)
        sys.exit(130)
    except (ValueError, RuntimeError, MemoryError, OSError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, default=_plain))
    else:
        print(render(result, russian))


def _plain(vote):
    return {name: getattr(vote, name) for name in vote.__slots__}


def check(models):
    """Report on every model, also after one fails. Return the exit code."""
    failed = 0
    for alias in models.aliases:
        try:
            print(f"{alias}: OK, {models.check(alias):.0f} s", flush=True)
        except (ValueError, RuntimeError, MemoryError, OSError) as exc:
            failed = 1
            print(f"{alias}: FAILED. {exc}", flush=True)
    return failed


def serve(assistant, port):
    from .server import NAME, make

    with make(assistant, port) as server:
        print(f"http://127.0.0.1:{server.server_port}/v1  model: {NAME}  Ctrl+C stops", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if server.active is not None:  # Otherwise closing would wait for the running attempt.
                server.active.cancel()


if __name__ == "__main__":
    main()
