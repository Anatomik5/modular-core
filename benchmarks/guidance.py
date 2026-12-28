"""Matched trial 03. Keep control and guided generations in separate append-only files."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import time

import psutil

from modular_core.core.exchange import question
from modular_core.pipeline import SYSTEM
from modular_core.runtime import LocalModels
from .evaluate import write_new
from .scale import prepare, verify as verify_previous
from .trial import HERE, MIB, Peak

STUDY = HERE / "study03"
GROUPS = dict(units=6, percentages=6, intervals=6, edge=6, legacy=4, general=4)
STAGES = {"control": ("eight", "four"), "guided": ("four", "eight")}


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def check(stage):
    hashes = verify_previous()["sha256"]
    for name in STAGES:
        for f, expected in read(STUDY / f"{name}.lock.json").items():
            if digest(HERE.parent / f) != expected:
                raise ValueError(f"Changed {f}")
        if stage == name:
            return hashes
    raise ValueError(stage)


def cases():
    rows = read(STUDY / "questions.json")
    if Counter(r["group"] for r in rows) != GROUPS:
        raise ValueError("Unexpected groups")
    for g, n in GROUPS.items():
        if Counter(r["lang"] for r in rows if r["group"] == g) != dict(ru=n // 2, en=n // 2):
            raise ValueError("Unbalanced language")
    for field in ("id", "question"):
        if len({r[field] for r in rows}) != len(rows):
            raise ValueError("Duplicate " + field)
    for row in rows:
        question(row["question"])
        if set(row) != {"id", "question", "lang", "group"}:
            raise ValueError("Invalid fields")
    random.Random(60333).shuffle(rows)
    return rows


def plans(text, stage, index, model):
    if stage == "control":
        modes = ["plain", "prior"]
        if (index + (model == "four")) % 2:
            modes.reverse()
    else:
        from modular_core.guided import GuidedPipeline

        modes = ["guided"]
    for mode in modes:
        before = time.perf_counter()
        if mode == "guided":
            app = GuidedPipeline()
            req = app.inspect(text)
        else:
            app = None
            req = prepare(text, "plain" if mode == "plain" else "full")
        yield mode, app, req, round((time.perf_counter() - before) * 1000, 4)


def context(req):
    return dict(
        prompt=req.prompt,
        sources=[json.loads(r)["source"] for r in req.packet.records],
        skipped=list(req.packet.skipped),
    )


def stream(out, stage):
    with (out / f"{stage}.jsonl").open(encoding="utf8") as log:
        for line in log:
            yield json.loads(line)


def run(config, out, stage):
    hashes = check(stage)
    rows = cases()
    pool = LocalModels.from_toml(config)
    for key in ("four", "eight", "server"):
        file = pool._server if key == "server" else pool._models[key]
        with file.open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != hashes[key]:
                raise ValueError("Unexpected local file")
    replies = {}
    if stage == "control":
        out.mkdir(parents=True, exist_ok=False)
    else:
        for item in stream(out, "control"):
            if "reply" in item:
                replies[item["model"], item["id"], item["prompt"]] = item["reply"]
        if len(replies) < len(rows) * 2:
            raise ValueError("Incomplete controls")
    with (out / f"{stage}.jsonl").open("x", encoding="utf8") as log:
        for model in STAGES[stage]:
            for _ in range(90):
                if (
                    psutil.virtual_memory().available
                    >= pool._models[model].stat().st_size + 640 * MIB
                ):
                    break
                time.sleep(3)
            else:
                raise MemoryError("Insufficient available memory")
            with pool, Peak() as peak:
                before = time.perf_counter()
                pool.complete(model, SYSTEM, "Reply with OK.", max_tokens=96)
                cold = round((time.perf_counter() - before) * 1000, 2)
                print(stage, model, "cold ms", cold, flush=True)
                n = 0
                for i, r in enumerate(rows):
                    for mode, app, req, ms in plans(r["question"], stage, i, model):
                        key = (model, r["id"], req.prompt)
                        item = dict(model=model, id=r["id"], mode=mode, prep_ms=ms, **context(req))
                        if key not in replies:
                            before = time.perf_counter()
                            reply = pool.complete(model, SYSTEM, req.prompt, max_tokens=96)
                            replies[key] = dict(
                                **reply, ms=round((time.perf_counter() - before) * 1000, 3)
                            )
                            item["reply"] = replies[key]
                            n += 1
                        if app is not None:
                            before = time.perf_counter()
                            item["review"] = app.verify(req, replies[key]["text"])
                            item["review_ms"] = round((time.perf_counter() - before) * 1000, 4)
                        log.write(json.dumps(item, ensure_ascii=False) + "\n")
                        log.flush()
                    print(stage, model, i + 1, "/", len(rows), "calls", n, flush=True)
            if not peak.samples:
                raise RuntimeError("Missing server samples")
            write_new(
                out / f"{stage}_{model}.json",
                dict(cold_ms=cold, rss=peak.rss, server=peak.server, samples=peak.samples, calls=n),
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=STAGES)
    parser.add_argument("config", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    run(args.config, args.out, args.stage)
