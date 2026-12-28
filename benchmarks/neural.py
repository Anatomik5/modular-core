"""Trial 04. Sequential GGUF recording and deterministic offline replay."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import random
import time

import psutil

from modular_core.core.exchange import question
from modular_core.ensemble import Ensemble
from modular_core.guided import GuidedPipeline
from modular_core.pipeline import SYSTEM
from modular_core.runtime import LocalModels
from .guidance import MIB, HERE, Peak, check, digest, read, write_new

STUDY = HERE / "study04"
GROUPS = ("logic", "code", "knowledge", "language", "planning", "math")
ALIASES = ("coder", "reasoner", "four", "eight")
ARMS = ("plain", "guided", "ensemble", "eight")
SEED = 40517


def verify():
    check("guided")
    lock = read(STUDY / "lock.json")
    for name, sha in lock["files"].items():
        if digest(HERE.parent / name) != sha:
            raise ValueError(f"Changed file: {name}")
    return lock["sha256"]


def cases():
    rows = read(STUDY / "questions.json")
    if (
        len(rows) != 48
        or len({r["id"] for r in rows}) != 48
        or len({question(r["question"]) for r in rows}) != 48
    ):
        raise ValueError("Expected distinct cases")
    for group in GROUPS:
        for lang in ("ru", "en"):
            if sum(r["group"] == group and r["lang"] == lang for r in rows) != 4:
                raise ValueError("Unbalanced groups")
    random.Random(SEED).shuffle(rows)
    return rows


def ms(start):
    return round((time.perf_counter() - start) * 1000, 5)


class Session:
    """Match an immutable call prefix, append missing calls only during recording."""

    def __init__(self, out, alias, pool=None):
        self.path = out / (alias + ".jsonl")
        self.pool = pool
        self.alias = alias
        self.index = 0
        self.log = None
        self.rows = []
        if self.path.exists():
            self.rows = [json.loads(line) for line in self.path.read_bytes().splitlines()]
        self.prefix = len(self.rows)
        self.cold = []
        self.meta = out / (alias + ".json")

    def __enter__(self):
        self.stack = ExitStack()
        return self

    def start(self):
        if self.pool is None or self.meta.exists():
            raise ValueError("Missing generation")
        weight = self.pool._models[self.alias]
        for _ in range(60):
            if psutil.virtual_memory().available >= weight.stat().st_size + 576 * MIB:
                break
            time.sleep(3)
        else:
            raise MemoryError("Not enough free RAM for " + self.alias)
        self.stack.enter_context(self.pool)
        self.peak = self.stack.enter_context(Peak())
        start = time.perf_counter()
        self.pool.complete(self.alias, SYSTEM, "Reply with OK.", max_tokens=96)
        self.cold.append(ms(start))
        self.log = self.stack.enter_context(self.path.open("a", encoding="utf8"))
        print(self.alias, "cold ms", self.cold[-1], flush=True)

    def call(self, desc, overhead):
        if self.index == len(self.rows):
            if not self.log:
                self.start()
            start = time.perf_counter()
            reply = self.pool.complete(
                self.alias, desc["system"], desc["prompt"], max_tokens=desc["cap"]
            )
            item = dict(request=desc, reply=reply, generation_ms=ms(start), prep=overhead)
            self.log.write(json.dumps(item, ensure_ascii=False) + "\n")
            self.log.flush()
            self.rows.append(item)
            print(self.alias, self.index + 1, flush=True)
        item = self.rows[self.index]
        self.index += 1
        reply = item["reply"]
        if (
            item["request"] != desc
            or set(item["prep"]) != set(overhead)
            or any(not 0 <= v < float("inf") for v in item["prep"].values())
            or not 0 < item["generation_ms"] < float("inf")
            or reply["stop"] not in ("limit", "eos")
            or type(reply["text"]) != str
            or not 0 <= reply["tokens"] <= desc["cap"]
        ):
            raise ValueError("Invalid trial record")
        return item

    def __exit__(self, kind, *args):
        self.stack.close()
        if kind:
            return
        if self.index != len(self.rows):
            raise ValueError("Extra calls")
        if self.log:
            if not self.peak.samples:
                raise ValueError("Missing peak")
            write_new(
                self.meta,
                dict(
                    cold_ms=self.cold[0],
                    rss=self.peak.rss,
                    server=self.peak.server,
                    samples=self.peak.samples,
                    calls=self.index,
                    recorded_here=self.index - self.prefix,
                ),
            )
        if self.index:
            meta = read(self.meta)
            if (
                meta["calls"] != self.index
                or min(meta[k] for k in ("rss", "server", "cold_ms", "samples")) <= 0
            ):
                raise ValueError("Invalid session")


def prepare(text, arm, app):
    if arm in ("plain", "eight"):
        return text, None
    engine = app if arm == "ensemble" else GuidedPipeline()
    req = engine.inspect(text)
    return req.prompt, (engine, req)


def batch(out, pool=None):
    rows = cases()
    apps = {}
    jobs = {}
    cost = {}
    result = {}
    for r in rows:
        q = r["id"]
        start = time.perf_counter()
        app = apps[q] = Ensemble()
        jobs[q] = app.plan(r["question"])
        if len(jobs[q]) > 1 or any(j.alias not in ALIASES[:2] for j in jobs[q]):
            raise ValueError("Out of budget")
        cost[q] = ms(start)
    prefer_large = (
        pool is not None
        and psutil.virtual_memory().available >= pool._models["eight"].stat().st_size + 576 * MIB
    )
    order = ("eight", *ALIASES[:-1]) if prefer_large else ALIASES
    for alias in order:
        with Session(out, alias, pool) as session:
            for i, r in enumerate(rows):
                q, text = r["id"], r["question"]
                if alias in ALIASES[:2]:
                    for j in jobs[q]:
                        if j.alias != alias:
                            continue
                        desc = dict(
                            id=q,
                            alias=alias,
                            system=j.system,
                            prompt=j.prompt,
                            cap=j.max_tokens,
                            source=j.source,
                        )
                        item = session.call(desc, {"plan": cost[q]})
                        start = time.perf_counter()
                        apps[q].remember(j, item["reply"])
                        cost[q] = item["prep"]["plan"] + item["generation_ms"] + ms(start)
                    continue
                modes = list(ARMS[:3]) if alias == "four" else ["eight"]
                random.Random(SEED + i).shuffle(modes)
                routes = {}
                for arm in modes:
                    start = time.perf_counter()
                    prompt, review = prepare(text, arm, apps[q])
                    prep = ms(start) + (cost[q] if arm == "ensemble" else 0)
                    routes.setdefault(prompt, {})[arm] = prep, review
                for prompt, profiles in routes.items():
                    desc = dict(
                        id=q, alias=alias, system=SYSTEM, prompt=prompt, cap=96, arms=list(profiles)
                    )
                    item = session.call(desc, {arm: v[0] for arm, v in profiles.items()})
                    for arm, (_, review) in profiles.items():
                        raw = item["reply"]["text"]
                        start = time.perf_counter()
                        verdict = (
                            review[0].verify(review[1], raw)
                            if review
                            else dict(text=raw, status="plain")
                        )
                        post = ms(start) if review else 0
                        result[q, arm] = dict(
                            **verdict,
                            ms=item["prep"][arm] + item["generation_ms"],
                            post_ms=post,
                            stop=item["reply"]["stop"],
                        )
                        if arm == "ensemble":
                            result[q, arm].update(review[1].decision["ensemble"])
    return result


def run(config, out):
    hashes = verify()
    pool = LocalModels.from_toml(config)
    for k in (*ALIASES, "server"):
        path = pool._server if k == "server" else pool._models[k]
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != hashes[k]:
                raise ValueError("Unexpected weights or server")
    out.mkdir(parents=True, exist_ok=True)
    if (out / "post.json").exists():
        raise FileExistsError("Already complete")
    data = batch(out, pool)
    write_new(out / "post.json", {q + "_" + a: r["post_ms"] for (q, a), r in data.items()})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("config", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    run(args.config, args.output)
