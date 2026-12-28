"""Controlled interface probe. Kept separate from the natural-language trial."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import secrets
from statistics import median
import time

import psutil

from .scale import STUDY, MIB, SYSTEM, LocalModels, Peak, plan, verify, write_new
from .scale_report import ARMS, SIZES, read

BASE = STUDY / "direct"


def cases():
    verify()
    expected = read(BASE / "lock.json")
    for file, digest in expected.items():
        if hashlib.sha256((BASE / file).read_bytes().replace(b"\r\n", b"\n")).hexdigest() != digest:
            raise ValueError("Probe changed")
    data = read(BASE / "questions.json")
    if (
        len(data) != 12
        or {row["id"] for row in data} != {f"d{n:02d}" for n in range(1, 13)}
        or len({r["question"] for r in data}) != 12
        or Counter(r["group"] for r in data) != dict(units=4, percent=4, clock=4)
    ):
        raise ValueError("Invalid direct set")
    random.Random(7812).shuffle(data)
    return data


def schedule(rows, block):
    for i, row in enumerate(rows):
        for prompt, modes in plan(row["question"], i, block):
            yield row["id"], prompt, modes


def run(config, out):
    rows = cases()
    pool = LocalModels.from_toml(config)
    lock = verify()
    for name in ("server", *SIZES):
        path = pool._server if name == "server" else pool._models[name]
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != lock["sha256"][name]:
                raise ValueError("Unexpected binary")
    out.mkdir(parents=True, exist_ok=False)
    with (out / "calls.jsonl").open("x", encoding="utf8") as log:
        for block, size in enumerate(SIZES):
            for _ in range(60):
                if (
                    psutil.virtual_memory().available
                    >= pool._models[size].stat().st_size + 640 * MIB
                ):
                    break
                time.sleep(3)
            else:
                raise MemoryError("Insufficient available RAM")
            with pool, Peak() as peak:
                pool.complete(size, SYSTEM, "Reply with OK.", max_tokens=96)
                for seq, (qid, prompt, modes) in enumerate(schedule(rows, block), 1):
                    t = time.perf_counter()
                    result = pool.complete(size, SYSTEM, prompt, max_tokens=96)
                    record = dict(
                        id=qid,
                        model=size,
                        prompt=prompt,
                        profiles=modes,
                        ms=round(1000 * (time.perf_counter() - t), 2),
                        **result,
                    )
                    log.write(json.dumps(record, ensure_ascii=False) + "\n")
                    log.flush()
                    print(size, seq, flush=True)
                if not peak.samples:
                    raise RuntimeError("No resource samples")
                write_new(out / f"{size}.json", dict(peak_bytes=peak.rss, samples=peak.samples))


def load(out):
    rows = cases()
    log = iter((out / "calls.jsonl").read_text(encoding="utf8").splitlines())
    result = {}
    for n, size in enumerate(SIZES):
        for q, prompt, modes in schedule(rows, n):
            item = json.loads(next(log, "null"))
            if (
                not item
                or (item["id"], item["model"], item["prompt"]) != (q, size, prompt)
                or set(item["profiles"]) != set(modes)
                or item["stop"] not in ("eos", "limit")
                or not 0 <= item["tokens"] <= 96
                or not item["ms"] > 0
            ):
                raise ValueError("Probe alignment")
            for mode, route in modes.items():
                measured = item["profiles"][mode]
                if (
                    measured["sources"] != route["sources"]
                    or measured["prep_ms"] < 0
                    or measured["skipped"] != json.loads(json.dumps(route["skipped"]))
                ):
                    raise ValueError("Probe route mismatch")
                result[q, size + "_" + mode] = item
    if next(log, None) is not None or len(result) != 120:
        raise ValueError("Incomplete probe")
    return result


def mask(out):
    data = load(out)
    refs = read(BASE / "rubrics.json")
    key = {}
    batch = []
    for r in sorted(cases(), key=lambda x: x["id"]):
        q = r["id"]
        options = sorted({data[q, a]["text"] for a in ARMS})
        secrets.SystemRandom().shuffle(options)
        ids = {s: q + chr(97 + i) for i, s in enumerate(options)}
        key[q] = {a: ids[data[q, a]["text"]] for a in ARMS}
        batch.append(
            dict(
                id=q, question=r["question"], rubric=refs[q], options={v: k for k, v in ids.items()}
            )
        )
    write_new(out / "blind.json", batch)
    write_new(out / "key.json", key)


def report(out):
    data = load(out)
    key = read(out / "key.json")
    grades = read(out / "grades.json")
    rows = cases()
    if set(grades) != {c for row in key.values() for c in row.values()} or any(
        type(v) != int or v not in (0, 1) for v in grades.values()
    ):
        raise ValueError("Incomplete grading")
    for item in rows:
        q = item["id"]
        if (
            set(key[q]) != set(ARMS)
            or not all(c.startswith(q) for c in key[q].values())
            or any(
                (key[q][a] == key[q][b]) != (data[q, a]["text"] == data[q, b]["text"])
                for a in ARMS
                for b in ARMS
            )
        ):
            raise ValueError("Inconsistent reply keys")
    scores = {}
    effects = {}
    for a in ARMS:
        counts = Counter(units=0, percent=0, clock=0)
        times = []
        for r in rows:
            q = r["id"]
            counts[r["group"]] += grades[key[q][a]]
            item = data[q, a]
            times.append(item["ms"] + item["profiles"][a.split("_")[1]]["prep_ms"])
        scores[a] = dict(
            full=sum(counts.values()), groups=dict(counts), median_ms=round(median(times), 2)
        )
    for size in SIZES:
        a, b = size + "_full", size + "_prior"
        ds = {q: grades[key[q][a]] - grades[key[q][b]] for q in key}
        effects[size] = dict(
            wins=sorted(q for q in ds if ds[q] > 0),
            losses=sorted(q for q in ds if ds[q] < 0),
            ties=list(ds.values()).count(0),
            changed=sorted(q for q in ds if data[q, a]["prompt"] != data[q, b]["prompt"]),
        )
    return dict(
        generations=len({id(x) for x in data.values()}),
        distinct_replies=len(grades),
        scores=scores,
        effects=effects,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["run", "mask", "report"])
    cli.add_argument("out", type=Path)
    cli.add_argument("--config", type=Path)
    args = cli.parse_args()
    if args.action == "run":
        if not args.config:
            cli.error("Specify --config")
        run(args.config, args.out)
    elif args.action == "mask":
        mask(args.out)
    else:
        print(json.dumps(report(args.out), indent=2))
