"""Trial 02: paired, incremental evaluation with one generation per distinct model input."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import re
import time

import psutil

from modular_core.core.exchange import question
from modular_core.experts.specialists import install
from modular_core.pipeline import SYSTEM
from modular_core.runtime import LocalModels
from .trial import HERE, MIB, ORDER, Peak, SIGNAL, build
from .evaluate import write_new

STUDY = HERE / "study02"
PROFILES = ("plain", "prior", "units", "percentages", "full")
NEW = ("units", "percentages", "intervals")
GROUPS = dict(units=4, percent=4, clock=4, edge=6, prior=6, general=6)
SEED = 92476


def read_cases():
    cases = json.loads((STUDY / "questions.json").read_bytes())
    if Counter(r["group"] for r in cases) != GROUPS:
        raise ValueError("Unbalanced groups")
    if {r["id"] for r in cases} != {f"s{i:02d}" for i in range(1, 31)}:
        raise ValueError("Invalid case IDs")
    seen = set()
    for row in cases:
        q = question(row["question"])
        if set(row) != {"id", "group", "question", "lang"} or q in seen:
            raise ValueError("Invalid question")
        seen.add(q)
    if sum(bool(SIGNAL.search(q)) for q in seen) != 2:
        raise ValueError("Expected two sensor cases")
    for group, n in GROUPS.items():
        if Counter(r["lang"] for r in cases if r["group"] == group) != dict(ru=n // 2, en=n // 2):
            raise ValueError("Unbalanced languages")
    random.Random(SEED).shuffle(cases)
    return cases


def prepare(text, profile):
    if profile not in PROFILES:
        raise ValueError(profile)
    app = build(None, profile != "plain", text)
    if profile in PROFILES[2:]:
        install(app.hub)
        if app.hub.names[-3:] != NEW:
            raise ValueError("Unexpected provider order")
        for name in NEW[PROFILES.index(profile) - 1 :]:
            app.hub.remove(name)
    request = app.inspect(text)
    if profile == "plain" and (app.hub.names or request.prompt != text):
        raise ValueError("Nonempty baseline")
    return request


def plan(text, index, block):
    """Group by the full writer input, including instructions after the packet."""
    profiles = list(PROFILES)
    # Rotate which request pays any one-off preparation cost.
    random.Random(SEED + block * 100 + index).shuffle(profiles)
    routes = {}
    for name in profiles:
        t = time.perf_counter()
        req = prepare(text, name)
        elapsed = (time.perf_counter() - t) * 1000
        route = routes.setdefault(req.prompt, {})
        route[name] = dict(
            prep_ms=round(elapsed, 4),
            skipped=req.packet.skipped,
            sources=[json.loads(r)["source"] for r in req.packet.records],
        )
    prompts = sorted(routes)
    if (index + block) % 2:
        prompts.reverse()
    return [(prompt, routes[prompt]) for prompt in prompts]


def verify():
    lock = json.loads((STUDY / "lock.json").read_bytes())
    for f, expected in lock["files"].items():
        data = (HERE.parent / f).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Changed file: {f}")
    return lock


def run(path, out):
    lock = verify()
    cases = read_cases()
    pool = LocalModels.from_toml(path)
    for k in ("server", "four", "eight"):
        artifact = pool._server if k == "server" else pool._models[k]
        with artifact.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != lock["sha256"][k]:
                raise ValueError("Unexpected binary")
    out.mkdir(parents=True, exist_ok=False)
    with (out / "generations.jsonl").open("x", encoding="utf8") as log:
        for block, (alias, half) in enumerate(ORDER):
            for _ in range(60):
                if (
                    psutil.virtual_memory().available
                    >= pool._models[alias].stat().st_size + 640 * MIB
                ):
                    break
                time.sleep(3)
            else:
                raise MemoryError("Insufficient available RAM")
            with pool, Peak() as peak:
                t = time.perf_counter()
                pool.complete(alias, SYSTEM, "Reply with OK.", max_tokens=96)
                cold = round((time.perf_counter() - t) * 1000, 2)
                print("Session", block, alias, "cold ms", cold, flush=True)
                for index, case in enumerate(cases[15 * half : 15 * half + 15]):
                    calls = plan(case["question"], index, block)
                    for prompt, profiles in calls:
                        t = time.perf_counter()
                        reply = pool.complete(alias, SYSTEM, prompt, max_tokens=96)
                        row = dict(
                            block=block,
                            model=alias,
                            id=case["id"],
                            prompt=prompt,
                            profiles=profiles,
                            generation_ms=round((time.perf_counter() - t) * 1000, 3),
                            **reply,
                        )
                        log.write(json.dumps(row, ensure_ascii=False) + "\n")
                        log.flush()
                    print(block, index + 1, "of 15 / calls", len(calls), flush=True)
                if not peak.samples:
                    raise RuntimeError("Missing resource samples")
                write_new(
                    out / f"session{block}.json",
                    dict(
                        block=block,
                        model=alias,
                        cold_ms=cold,
                        rss_bytes=peak.rss,
                        server_peak_bytes=peak.server,
                        samples=peak.samples,
                    ),
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    run(args.config, args.out)
