"""Record one invocation per writer/question. Run qualification before the final suite."""

import argparse
from collections import Counter
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import random
import time

from modular_core.qualified import Profile, QualifiedPipeline
from .neural import (
    HERE,
    MIB,
    SYSTEM,
    LocalModels,
    Session,
    digest,
    ms,
    question,
    read,
    verify as prior,
)

STUDY = HERE / "study05"
EXPERTS = {"code": "code7", "math": "math7"}
BASE = "eight"
LARGE = "fourteen"
ALIASES = (BASE, *EXPERTS.values(), LARGE)
BUDGET = 7500
CAL = "qualification"
FINAL = "final"
ARMS = ("base", "ungated", "qualified", "reference")


def verify(stage):
    prior()
    doc = read(STUDY / "lock.json")
    for name, sha in doc["files"].items():
        if digest(HERE.parent / name) != sha:
            raise ValueError("Changed " + name)
    if stage == FINAL:
        for name, sha in read(STUDY / "profile.lock.json").items():
            if digest(HERE.parent / name) != sha:
                raise ValueError("Changed " + name)
    return doc["sha256"]


def cases(stage):
    if stage not in (CAL, FINAL):
        raise ValueError(stage)
    rows = read(STUDY / stage / "questions.json")
    groups = list(EXPERTS) + (["general", "reasoning"] if stage == FINAL else [])
    expected = Counter({(g, lang): 4 for g in groups for lang in ("ru", "en")})
    if (
        Counter((r["group"], r["lang"]) for r in rows) != expected
        or len({question(r["question"]) for r in rows}) != len(rows)
        or len({r["id"] for r in rows}) != len(rows)
    ):
        raise ValueError("Unbalanced or duplicate input")
    random.Random(5051 if stage == CAL else 5052).shuffle(rows)
    return rows


def profile():
    return Profile.from_dict(read(STUDY / "profile.json"))


def route(app, text):
    start = time.perf_counter()
    d = app.route(text)
    elapsed = ms(start)
    writers = dict(
        base=BASE, ungated=EXPERTS.get(d.domain, BASE), qualified=d.alias, reference=LARGE
    )
    return writers, asdict(d), elapsed


def schedule(stage):
    app = QualifiedPipeline(profile()) if stage == FINAL else None
    for r in cases(stage):
        q, text = r["id"], r["question"]
        if app:
            writers, decision, elapsed = route(app, text)
        else:
            writers = {"base": BASE, "candidate": EXPERTS[r["group"]]}
            decision = None
            elapsed = 0
        # Reference-only domain labels never enter a routing decision or a model prompt.
        for alias in ALIASES:
            arms = [a for a, w in writers.items() if w == alias]
            if not arms and alias != EXPERTS.get(r["group"]):
                continue
            desc = dict(
                id=q, alias=alias, prompt=text, system=SYSTEM, cap=96, arms=arms, decision=decision
            )
            yield desc, {a: elapsed if a in ("ungated", "qualified") else 0 for a in arms}


def collect(stage, out, alias, pool=None):
    if alias not in ALIASES or (stage == CAL and alias == LARGE):
        raise ValueError(alias)
    if pool:
        hashes = verify(stage)
        for key, path in [("server", pool._server), (alias, pool._models[alias])]:
            with path.open("rb") as fp:
                if hashlib.file_digest(fp, "sha256").hexdigest() != hashes[key]:
                    raise ValueError("Wrong binary: " + key)
        out.mkdir(parents=True, exist_ok=True)
    result = {}
    with Session(out, alias, pool) as session:
        for desc, overhead in schedule(stage):
            if desc["alias"] == alias:
                result[desc["id"], alias] = session.call(desc, overhead)
    return result


def replay(stage, out):
    verify(stage)
    data = {}
    for alias in ALIASES if stage == FINAL else ALIASES[:-1]:
        data.update(collect(stage, out, alias))
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=(CAL, FINAL))
    cli.add_argument("alias", choices=ALIASES)
    cli.add_argument("config", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    collect(args.stage, args.out, args.alias, LocalModels.from_toml(args.config))
