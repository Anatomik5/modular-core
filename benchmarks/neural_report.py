"""Offline reconstruction, masking and reporting for trial 04."""

import argparse
from collections import Counter
from itertools import combinations
import json
from math import ceil
from pathlib import Path
import secrets
from statistics import median

from .evaluate import paired
from .guidance_report import resolve
from .neural import ALIASES, ARMS, GROUPS, MIB, STUDY, batch, cases, read, verify, write_new


def reconstruct(out):
    verify()
    data = batch(out)
    post = read(out / "post.json")
    if len(post) != len(data) or any(not 0 <= v < float("inf") for v in post.values()):
        raise ValueError("Invalid postprocessing times")
    for (q, a), info in data.items():
        info["ms"] += post[q + "_" + a]
        info.pop("post_ms")
    return data


def sheet(data, key=None):
    refs = read(STUDY / "rubrics.json")
    result = []
    mapping = {}
    for r in sorted(cases(), key=lambda x: x["id"]):
        q = r["id"]
        texts = sorted({data[q, a]["text"] for a in ARMS})
        codes = [q + chr(97 + i) for i in range(len(texts))]
        if key is None:
            secrets.SystemRandom().shuffle(texts)
            options = dict(zip(codes, texts))
        else:
            options = {key[q][a]: data[q, a]["text"] for a in ARMS}
            if sorted(options) != codes or sorted(options.values()) != texts:
                raise ValueError("Invalid answer mapping")
        labels = {v: k for k, v in options.items()}
        mapping[q] = {a: labels[data[q, a]["text"]] for a in ARMS}
        result.append(dict(id=q, question=r["question"], rubric=refs[q], options=options))
    if key is not None and key != mapping:
        raise ValueError("Key mismatch")
    return result, mapping


def mask(out):
    blind, key = sheet(reconstruct(out))
    write_new(out / "blind.json", blind)
    write_new(out / "key.json", key)


def compare(data, rows, key, grades, sessions):
    def delta(a, b, ids):
        wins = [q for q in ids if grades[key[q][a]] > grades[key[q][b]]]
        losses = [q for q in ids if grades[key[q][a]] < grades[key[q][b]]]
        return dict(
            wins=wins,
            losses=losses,
            ties=len(ids) - len(wins) - len(losses),
            changed=[q for q in ids if key[q][a] != key[q][b]],
            p=paired(len(wins), len(losses)),
        )

    scores = {}
    for arm in ARMS:
        by_group = Counter(dict.fromkeys(GROUPS, 0))
        langs = Counter(ru=0, en=0)
        times = []
        for q, r in rows.items():
            grade = grades[key[q][arm]]
            by_group[r["group"]] += grade
            langs[r["lang"]] += grade
            times.append(data[q, arm]["ms"])
        aliases = ALIASES[:3] if arm == "ensemble" else ("eight" if arm == "eight" else "four",)
        scores[arm] = dict(
            total=sum(by_group.values()),
            groups=dict(by_group),
            language=dict(langs),
            peak_mib=round(max(sessions[s]["rss"] for s in aliases if s in sessions) / MIB, 1),
            median_s=round(median(times) / 1000, 3),
            p95_s=round(sorted(times)[ceil(len(times) * 0.95) - 1] / 1000, 3),
            total_s=round(sum(times) / 1000, 3),
            limits=sum(data[q, arm]["stop"] == "limit" for q in rows),
        )
    coverage = {}
    for source in ALIASES[:2]:
        planned = [q for q in rows if source in data[q, "ensemble"]["planned"]]
        delivered = [q for q in rows if source in data[q, "ensemble"]["delivered"]]
        coverage[source] = dict(
            planned=planned, delivered=delivered, effect=delta("ensemble", "guided", planned)
        )
    primary = delta("ensemble", "eight", rows)
    primary["less_memory"] = scores["ensemble"]["peak_mib"] < scores["eight"]["peak_mib"]
    primary["sample_win"] = primary["less_memory"] and len(primary["wins"]) > len(primary["losses"])
    primary["passes_threshold"] = primary["sample_win"] and primary["p"] < 0.05
    return dict(
        primary=primary,
        neural=delta("ensemble", "guided", rows),
        scores=scores,
        coverage=coverage,
        pairs={b + " vs " + a: delta(b, a, rows) for a, b in combinations(ARMS, 2)},
    )


def report(out):
    data = reconstruct(out)
    blind, key = sheet(data, read(out / "key.json"))
    if blind != read(out / "blind.json"):
        raise ValueError("Masked text mismatch")
    grades, agreement = resolve(blind, read(out / "reviews.json"))
    sessions = {
        alias: read(out / (alias + ".json"))
        for alias in ALIASES
        if (out / (alias + ".json")).exists()
    }
    rows = {r["id"]: r for r in sorted(cases(), key=lambda x: x["id"])}
    result = compare(data, rows, key, grades, sessions)
    return dict(
        **result,
        distinct=len(grades),
        agreement=agreement,
        comparisons=len(data),
        calls=sum(v["calls"] for v in sessions.values()),
        sessions=sessions,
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
