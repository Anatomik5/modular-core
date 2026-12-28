"""Validate, mask and compare the frozen generations of trial 03 without model weights."""

import argparse
from collections import Counter
from itertools import combinations
import json
from math import ceil, isfinite
from pathlib import Path
import secrets
from statistics import median

from .evaluate import paired, write_new
from .guidance import GROUPS, MIB, STAGES, STUDY, cases, check, context, plans, read, stream

SIZES = ("four", "eight")
ARMS = tuple(s + "_" + m for s in SIZES for m in ("plain", "prior", "raw", "guided"))
MAIN = ("four_guided", "eight_plain", "four_plain", "eight_guided")
TARGET = ("units", "percentages", "intervals")


def replay(out):
    check("guided")
    replies = {}
    answers = {}
    resources = {}
    for stage, models in STAGES.items():
        lines = stream(out, stage)
        for model in models:
            calls = 0
            for index, r in enumerate(cases()):
                q = r["id"]
                for mode, app, req, _ in plans(r["question"], stage, index, model):
                    item = next(lines, None)
                    if (
                        not item
                        or (item["model"], item["id"], item["mode"]) != (model, q, mode)
                        or any(
                            json.loads(json.dumps(v)) != item[k] for k, v in context(req).items()
                        )
                        or not 0 <= item["prep_ms"] < float("inf")
                    ):
                        raise ValueError("Mismatched input")
                    key = model, q, req.prompt
                    if ("reply" in item) != (key not in replies):
                        raise ValueError("Missing or duplicate generation")
                    if key not in replies:
                        reply = item["reply"]
                        if (
                            not isinstance(reply["text"], str)
                            or not 0 < reply["ms"] < float("inf")
                            or reply["stop"] not in ("eos", "limit")
                            or type(reply["tokens"]) != int
                            or not 0 <= reply["tokens"] <= 96
                        ):
                            raise ValueError("Invalid completion")
                        replies[key] = reply
                        calls += 1
                    reply = replies[key]
                    data = dict(
                        text=reply["text"],
                        sources=item["sources"],
                        stop=reply["stop"],
                        ms=reply["ms"] + item["prep_ms"],
                    )
                    if mode == "guided":
                        answers[q, model + "_raw"] = data
                        review = app.verify(req, reply["text"])
                        if (
                            item["review"] != review
                            or not 0 <= item["review_ms"] < float("inf")
                            or (review["status"] == "corrected")
                            != (review["text"] != reply["text"])
                        ):
                            raise ValueError("Invalid review")
                        data = {**data, **review, "ms": data["ms"] + item["review_ms"]}
                    answers[q, model + "_" + mode] = data
            name = stage + "_" + model
            res = read(out / (name + ".json"))
            if res["calls"] != calls or any(
                not isfinite(res[f]) or res[f] <= 0 for f in ("rss", "server", "samples", "cold_ms")
            ):
                raise ValueError("Bad session")
            resources[name] = dict(
                calls=calls,
                peak_tree_mib=round(res["rss"] / MIB, 1),
                peak_server_mib=round(res["server"] / MIB, 1),
                cold_ms=res["cold_ms"],
            )
        if next(lines, None) is not None:
            raise ValueError("Trailing generations")
    return answers, resources


def sheet(answers, key=None):
    rubrics = read(STUDY / "rubrics.json")
    batch = []
    mapping = {}
    for r in sorted(cases(), key=lambda x: x["id"]):
        q = r["id"]
        texts = sorted({answers[q, a]["text"] for a in ARMS})
        codes = [q + chr(97 + i) for i in range(len(texts))]
        if key is None:
            secrets.SystemRandom().shuffle(texts)
            code = dict(zip(texts, codes))
        else:
            code = {answers[q, a]["text"]: key[q][a] for a in ARMS}
            if sorted(code.values()) != codes:
                raise ValueError("Invalid option IDs")
        mapping[q] = {a: code[answers[q, a]["text"]] for a in ARMS}
        batch.append(
            dict(
                id=q,
                question=r["question"],
                rubric=rubrics[q],
                options={v: k for k, v in sorted(code.items(), key=lambda pair: pair[1])},
            )
        )
    if key is not None and key != mapping:
        raise ValueError("Inconsistent mapping")
    return batch, mapping


def mask(out):
    answers, _ = replay(out)
    batch, key = sheet(answers)
    write_new(out / "blind.json", batch)
    write_new(out / "key.json", key)


def resolve(batch, reviews):
    codes = {code for row in batch for code in row["options"]}
    first, second = reviews["first"], reviews["second"]
    for grades in (first, second):
        if set(grades) != codes or any(type(v) != int or v not in (0, 1) for v in grades.values()):
            raise ValueError("Incomplete grades")
    conflicts = {c for c in codes if first[c] != second[c]}
    rulings = reviews["adjudication"]
    if set(rulings) != conflicts:
        raise ValueError("Check disagreements")
    grades = dict(first)
    for c, (grade, reason) in rulings.items():
        if (
            type(grade) != int
            or grade not in (0, 1)
            or not isinstance(reason, str)
            or not reason.strip()
        ):
            raise ValueError("Missing adjudication")
        grades[c] = grade
    return grades, len(codes) - len(conflicts)


def report(out):
    answers, resources = replay(out)
    batch, key = sheet(answers, read(out / "key.json"))
    if batch != read(out / "blind.json"):
        raise ValueError("Masked text changed")
    grades, agree = resolve(batch, read(out / "reviews.json"))
    rows = {r["id"]: r for r in sorted(cases(), key=lambda x: x["id"])}
    scores = {}

    def grade(q, a):
        return grades[key[q][a]]

    for a in ARMS:
        groups = Counter(dict.fromkeys(GROUPS, 0))
        langs = Counter(ru=0, en=0)
        times = []
        triggers = []
        targeted = []
        cuts = 0
        for q, r in rows.items():
            item = answers[q, a]
            g = r["group"]
            groups[g] += grade(q, a)
            langs[r["lang"]] += grade(q, a)
            times.append(item["ms"])
            cuts += item["stop"] == "limit"
            if set(item["sources"]).intersection(TARGET):
                triggers.append(q)
                if g in item["sources"]:
                    targeted.append(q)
        target = sum(groups[g] for g in TARGET)
        scores[a] = dict(
            total=sum(groups.values()),
            target=target,
            transfer=sum(groups.values()) - target,
            groups=dict(groups),
            langs=dict(langs),
            specialists=triggers,
            on_target=targeted,
            outside_target=[q for q in triggers if rows[q]["group"] not in TARGET],
            limits=cuts,
            median_ms=round(median(times), 3),
            p95_ms=round(sorted(times)[ceil(0.95 * len(times)) - 1], 3),
        )

    def delta(a, b):
        wins = [q for q in rows if grade(q, a) > grade(q, b)]
        losses = [q for q in rows if grade(q, a) < grade(q, b)]
        changed = [q for q in rows if answers[q, a]["text"] != answers[q, b]["text"]]
        return dict(
            wins=wins, losses=losses, ties=len(rows) - len(wins) - len(losses), changed=changed
        )

    primary = delta(*MAIN[:2])
    primary["p"] = paired(len(primary["wins"]), len(primary["losses"]))
    effects = {}
    for model in SIZES:
        plain, prior, raw, final = (model + "_" + m for m in ("plain", "prior", "raw", "guided"))
        effects[model] = dict(
            previous=delta(prior, plain),
            routing=delta(raw, prior),
            verification=delta(final, raw),
            net=delta(final, prior),
            checks={q: answers[q, final]["status"] for q in rows},
        )
    return dict(
        primary=primary,
        scores=scores,
        effects=effects,
        resources=resources,
        main={a + " vs " + b: delta(a, b) for a, b in combinations(MAIN, 2)},
        comparisons=len(answers),
        calls=sum(r["calls"] for r in resources.values()),
        unique=len(grades),
        agreement=agree,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("mask", "report"))
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    if args.action == "mask":
        mask(args.out)
    else:
        print(json.dumps(report(args.out), indent=2))
