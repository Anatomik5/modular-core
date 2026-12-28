"""Masked assessment, qualification and paired replay for trial 05."""

import argparse
from collections import Counter
from itertools import combinations
import json
from math import ceil
from pathlib import Path
import secrets
from statistics import median

from modular_core.qualified import qualify
from .evaluate import paired, write_new
from .guidance_report import resolve
from .selection import (
    ALIASES,
    ARMS,
    BASE,
    BUDGET,
    CAL,
    EXPERTS,
    FINAL,
    MIB,
    STUDY,
    cases,
    profile,
    read,
    replay,
    verify,
)


def sheet(data, rows, refs, key=None):
    batch = []
    mapping = {}
    for q, row in rows.items():
        labels = {a: item["reply"]["text"] for (i, a), item in data.items() if i == q}
        texts = sorted(set(labels.values()))
        codes = [q + chr(97 + i) for i in range(len(texts))]
        if key is None:
            secrets.SystemRandom().shuffle(texts)
            options = dict(zip(codes, texts))
        else:
            options = {key[q][a]: text for a, text in labels.items()}
            if sorted(options) != codes or sorted(options.values()) != texts:
                raise ValueError("Answer mapping mismatch")
        reverse = {v: k for k, v in options.items()}
        mapping[q] = {a: reverse[t] for a, t in labels.items()}
        batch.append(dict(id=q, question=row["question"], rubric=refs[q], options=options))
    if key is not None and key != mapping:
        raise ValueError("Invalid key")
    return batch, mapping


def evaluate(stage, out, mask=False):
    data = replay(stage, out)
    rows = {r["id"]: r for r in sorted(cases(stage), key=lambda r: r["id"])}
    refs = read(STUDY / stage / "rubrics.json")
    batch, key = sheet(data, rows, refs, None if mask else read(out / "key.json"))
    if mask:
        write_new(out / "blind.json", batch)
        write_new(out / "key.json", key)
        return
    if batch != read(out / "blind.json"):
        raise ValueError("Changed masked answer")
    grades, agreement = resolve(batch, read(out / "reviews.json"))
    scores = {(q, a): grades[key[q][a]] for q, a in data}
    sessions = {a: read(out / (a + ".json")) for a in ALIASES if a in {k[1] for k in data}}
    peaks = {a: round(v["rss"] / MIB, 2) for a, v in sessions.items()}
    common = dict(agreement=agreement, distinct=len(grades), calls=len(data), peaks=peaks)
    groups = {
        g: [q for q, r in rows.items() if r["group"] == g]
        for g in sorted({r["group"] for r in rows.values()})
    }
    domain_scores = {
        g: {a: [scores[q, a] for q in groups[g]] for a in (BASE, candidate)}
        for g, candidate in EXPERTS.items()
    }
    if stage == CAL:
        hashes = verify(CAL)
        p = qualify(
            base=BASE,
            peaks=peaks,
            scores=domain_scores,
            budget_mib=BUDGET,
            hashes={a: hashes[a] for a in peaks},
        )
        return dict(**common, domains=domain_scores, admitted=p.winners, profile=p.to_dict())
    routes = {q: {} for q in rows}
    for (q, a), item in data.items():
        for arm in item["request"]["arms"]:
            if arm in routes[q]:
                raise ValueError("Duplicate assignment")
            routes[q][arm] = a
    if any(set(v) != set(ARMS) for v in routes.values()):
        raise ValueError("Incomplete assignment")

    def win(q, arm):
        return scores[q, routes[q][arm]]

    def delta(a, b):
        wins = [q for q in rows if win(q, a) > win(q, b)]
        losses = [q for q in rows if win(q, a) < win(q, b)]
        return dict(
            wins=wins,
            losses=losses,
            ties=len(rows) - len(wins) - len(losses),
            p=paired(len(wins), len(losses)),
        )

    arms = {}
    for arm in ARMS:
        times = []
        used = Counter()
        limits = 0
        for q in rows:
            a = routes[q][arm]
            used[a] += 1
            item = data[q, a]
            times.append(item["generation_ms"] + item["prep"][arm])
            limits += item["reply"]["stop"] == "limit"
        arms[arm] = dict(
            total=sum(win(q, arm) for q in rows),
            used=dict(used),
            limits=limits,
            groups={g: sum(win(q, arm) for q in ids) for g, ids in groups.items()},
            langs={
                l: sum(win(q, arm) for q, r in rows.items() if r["lang"] == l) for l in ("ru", "en")
            },
            peak_mib=max(peaks[a] for a in used),
            median_s=round(median(times) / 1000, 3),
            p95_s=round(sorted(times)[ceil(len(rows) * 0.95) - 1] / 1000, 3),
        )
    main = delta("qualified", "reference")
    main["less_ram"] = arms["qualified"]["peak_mib"] < arms["reference"]["peak_mib"]
    main["sample_win"] = main["less_ram"] and len(main["wins"]) > len(main["losses"])
    main["increment"] = arms["qualified"]["total"] - arms["base"]["total"]
    return dict(
        **common,
        primary=main,
        arms=arms,
        domains=domain_scores,
        pairs={b + " vs " + a: delta(b, a) for a, b in combinations(ARMS, 2)},
        routes=routes,
        admitted=profile().winners,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=(CAL, FINAL))
    parser.add_argument("action", choices=("mask", "report"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    result = evaluate(args.stage, args.directory, args.action == "mask")
    if result:
        print(json.dumps(result, indent=2))
