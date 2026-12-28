"""One interactive cold-start and one same-session repeat on a development example."""

import argparse
from pathlib import Path
import time

from .neural import Ensemble, LocalModels, Peak, ms, write_new

DEMO = "Why do shadows change length during the day?"


def demo(config, out):
    calls = []
    with LocalModels.from_toml(config) as pool, Peak() as peak:

        class Timed:
            def complete(self, alias, system, prompt, max_tokens):
                start = time.perf_counter()
                reply = pool.complete(alias, system, prompt, max_tokens)
                calls.append(dict(model=alias, elapsed_ms=ms(start)))
                return reply

        app = Ensemble(Timed())
        runs = []
        for _ in range(2):
            before = len(calls)
            start = time.perf_counter()
            result = app.answer(DEMO, "four")
            runs.append(dict(total_ms=ms(start), steps=calls[before:], response=result))
    write_new(out, dict(question=DEMO, runs=runs, peak_bytes=peak.rss))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("config", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    demo(args.config, args.output)
