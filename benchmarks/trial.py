"""Measure final answers in matched pairs. Run with python -m benchmarks.trial CONFIG OUTPUT."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import re
import threading
import time

import psutil

from examples.sensors import contact, grayscale
from modular_core import Pipeline
from modular_core.core.exchange import question
from modular_core.experts.finger import State
from modular_core.runtime import LocalModels

HERE = Path(__file__).parent
SIGNAL = re.compile(r"pixels=\[([0-9, ]+)\]\s+force=(0(?:\.\d+)?|1(?:\.0+)?)\b")
ORDER = (("eight", 0), ("four", 0), ("four", 1), ("eight", 1))
MIB = 2**20


def inputs(path=HERE / "questions.json"):
    rows = json.loads(path.read_bytes())
    if (
        len(rows) != 24
        or Counter(x["group"] for x in rows) != Counter(calc=6, boundary=6, general=6, dual=6)
        or len({x["id"] for x in rows}) != 24
        or len({x["question"] for x in rows}) != 24
    ):
        raise ValueError("Expected 24 distinct cases and four equal groups")
    for row in rows:
        q = question(row["question"])
        if set(row) != {"id", "group", "question"} or bool(SIGNAL.search(q)) != (
            row["group"] == "dual"
        ):
            raise ValueError(row["id"])
    random.Random(80621).shuffle(rows)
    return rows


def build(models, enabled, text):
    app = Pipeline(models, tools=enabled)
    if enabled and (m := SIGNAL.search(text)):
        pixels = bytes(int(v) for v in m[1].split(","))
        _, touch = contact(State(), surface=0, duration=1, force=float(m[2]))
        app.hub.mount("image", grayscale(pixels))
        app.hub.mount("touch", touch)
    return app


class Peak:
    """Sample the process tree, including file-backed pages and the measuring host."""

    def __init__(self):
        self.host = psutil.Process()
        self.stop = threading.Event()
        self.rss = self.server = self.samples = 0
        self.thread = threading.Thread(target=self.poll, daemon=True)

    def poll(self):
        while not self.stop.is_set():
            try:
                processes = [self.host] + self.host.children(recursive=True)
                infos = [(p.name(), p.memory_info()) for p in processes]
                live = [m for n, m in infos if n.lower() == "llama-server.exe"]
                if live:
                    self.rss = max(self.rss, sum(m.rss for _, m in infos))
                    self.server = max(self.server, *(m.peak_wset for m in live))
                    self.samples += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
            self.stop.wait(0.05)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.stop.set()
        self.thread.join()


class Capture:
    def __init__(self, pool):
        self.pool = pool

    def complete(self, alias, system, prompt, max_tokens):
        self.prompt = prompt
        return self.pool.complete(alias, system, prompt, max_tokens=max_tokens)


def measure(pool, alias, text, enabled):
    writer = Capture(pool)
    start = time.perf_counter()
    result = build(writer, enabled, text).answer(text, alias)
    elapsed = round((time.perf_counter() - start) * 1000, 2)
    return dict(ms=elapsed, prompt=writer.prompt, **result)


def run(config, output):
    rows = inputs()
    lock = json.loads((HERE / "freeze.json").read_bytes())
    pool = LocalModels.from_toml(config)
    for filename, expected in lock["files"].items():
        if (
            hashlib.sha256((HERE / filename).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            != expected
        ):
            raise ValueError(f"Input changed: {filename}")
    for key, path in [
        ("server", pool._server),
        ("four", pool._models["four"]),
        ("eight", pool._models["eight"]),
    ]:
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != lock["sha256"][key]:
                raise ValueError(f"Unexpected artifact: {key}")
    output.mkdir(parents=True, exist_ok=False)
    with (output / "answers.jsonl").open("x", encoding="utf8") as log:
        for block, (alias, half) in enumerate(ORDER):
            print("Starting", block, alias, flush=True)
            for _ in range(60):
                if (
                    psutil.virtual_memory().available
                    >= pool._models[alias].stat().st_size + 640 * MIB
                ):
                    break
                time.sleep(3)
            else:
                raise MemoryError("Insufficient headroom")
            with pool, Peak() as peak:
                first = bool(block % 2)
                cold = measure(pool, alias, "Reply with OK.", first)
                print("Cold request (ms)", cold["ms"], flush=True)
                for pos, row in enumerate(rows[half * 12 : half * 12 + 12]):
                    modular_first = bool((pos + (alias == "eight") + half) % 2)
                    for enabled in (modular_first, not modular_first):
                        arm = alias + ("_plus" if enabled else "_plain")
                        try:
                            result = measure(pool, alias, row["question"], enabled)
                        except (RuntimeError, OSError, ValueError, MemoryError) as exc:
                            result = dict(
                                ms=None,
                                prompt=None,
                                text="",
                                stop="error",
                                tokens=0,
                                error=type(exc).__name__,
                            )
                        record = dict(block=block, id=row["id"], arm=arm, **result)
                        log.write(json.dumps(record, ensure_ascii=False) + "\n")
                        log.flush()
                        print(block, pos + 1, arm, result["ms"], result["stop"], flush=True)
                        if result["stop"] == "error":
                            raise RuntimeError("Incomplete run. Preserve the log for inspection.")
                if not peak.samples:
                    raise RuntimeError("No server samples")
                stats = dict(
                    block=block,
                    alias=alias,
                    modular_first_cold=first,
                    cold_ms=cold["ms"],
                    rss_bytes=peak.rss,
                    server_peak_bytes=peak.server,
                    samples=peak.samples,
                )
                (output / f"block{block}.json").write_text(json.dumps(stats), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.config, args.output)
