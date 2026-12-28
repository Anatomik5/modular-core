"""Mask and audit the paired experiment. No model weights required."""

import argparse
from collections import Counter
from itertools import combinations
import json
from math import ceil
from pathlib import Path
import secrets
from statistics import median

from .evaluate import paired, write_new
from .scale import GROUPS, MIB, ORDER, PROFILES, STUDY, plan, read_cases, verify

SIZES = ("four", "eight")
ARMS = tuple(s + "_" + p for s in SIZES for p in PROFILES)


def read(path):
    return json.loads(path.read_bytes())


def matched(out):
    verify()
    rows = read_cases()
    answers = {}
    lines = iter((out / "generations.jsonl").read_text(encoding="utf8").splitlines())
    for block, (size, half) in enumerate(ORDER):
        for i, row in enumerate(rows[half * 15 : half * 15 + 15]):
            for prompt, modes in plan(row["question"], i, block):
                item = json.loads(next(lines, "null"))
                if not item or (item["id"], item["model"], item["block"], item["prompt"]) != (
                    row["id"],
                    size,
                    block,
                    prompt,
                ):
                    raise ValueError("Incomplete, reordered or changed input")
                if (
                    set(modes) != set(item["profiles"])
                    or item["stop"] not in ("limit", "eos")
                    or not 0 <= item["tokens"] <= 96
                    or not isinstance(item["text"], str)
                    or not 0 < item["generation_ms"] < float("inf")
                ):
                    raise ValueError("Invalid generation")
                for mode, expected in modes.items():
                    route = item["profiles"][mode]
                    if (
                        expected["sources"] != route["sources"]
                        or json.loads(json.dumps(expected["skipped"])) != route["skipped"]
                        or not 0 <= route["prep_ms"] < float("inf")
                    ):
                        raise ValueError("Changed routing")
                    answers[row["id"], size + "_" + mode] = item
    if next(lines, None) is not None or len(answers) != len(rows) * len(ARMS):
        raise ValueError("Unexpected rows")
    return answers


def blind(out):
    answers = matched(out)
    rubrics = read(STUDY / "rubrics.json")
    batch = []
    key = {}
    for row in sorted(read_cases(), key=lambda x: x["id"]):
        qid = row["id"]
        texts = sorted({answers[qid, a]["text"] for a in ARMS})
        secrets.SystemRandom().shuffle(texts)
        code = {s: qid + chr(97 + i) for i, s in enumerate(texts)}
        key[qid] = {a: code[answers[qid, a]["text"]] for a in ARMS}
        batch.append(
            dict(
                id=qid,
                question=row["question"],
                rubric=rubrics[qid],
                options={v: k for k, v in code.items()},
            )
        )
    write_new(out / "blind.json", batch)
    write_new(out / "key.json", key)


def stats(out):
    answers = matched(out)
    grades = read(out / "grades.json")
    key = read(out / "key.json")
    cases = read_cases()
    ids = sorted(row["id"] for row in cases)
    if sorted(key) != ids or set(grades) != {c for row in key.values() for c in row.values()}:
        raise ValueError("Incomplete grades")
    for q in ids:
        if set(key[q]) != set(ARMS) or any(
            not c.startswith(q) or type(grades[c]) != int or grades[c] not in (0, 1)
            for c in key[q].values()
        ):
            raise ValueError("Invalid grade or key")
        for a, b in combinations(ARMS, 2):
            if (answers[q, a]["text"] == answers[q, b]["text"]) != (key[q][a] == key[q][b]):
                raise ValueError("Duplicate masking mismatch")
    sessions = [read(out / f"session{i}.json") for i in range(len(ORDER))]
    for i, s in enumerate(sessions):
        if (
            s["block"] != i
            or s["model"] != ORDER[i][0]
            or min(s["samples"], s["cold_ms"], s["rss_bytes"], s["server_peak_bytes"]) <= 0
        ):
            raise ValueError("Invalid session")
    scores = {}
    for a in ARMS:
        name = a.split("_")[1]
        times = []
        groups = Counter(dict.fromkeys(GROUPS, 0))
        languages = Counter(ru=0, en=0)
        counts = Counter(changed=0, truncated=0, skipped=0)
        for case in cases:
            q = case["id"]
            row = answers[q, a]
            groups[case["group"]] += grades[key[q][a]]
            languages[case["lang"]] += grades[key[q][a]]
            counts["changed"] += row["prompt"] != case["question"]
            counts["truncated"] += row["stop"] == "limit"
            counts["skipped"] += bool(row["profiles"][name]["skipped"])
            times.append(row["generation_ms"] + row["profiles"][name]["prep_ms"])
        scores[a] = dict(
            full=sum(groups.values()),
            groups=dict(groups),
            language=dict(languages),
            target=sum(groups[k] for k in ("units", "percent", "clock")),
            median_ms=round(median(times), 2),
            p95_ms=round(sorted(times)[ceil(len(times) * 0.95) - 1], 2),
            **counts,
        )

    def delta(a, b):
        wins = [q for q in ids if grades[key[q][a]] > grades[key[q][b]]]
        losses = [q for q in ids if grades[key[q][a]] < grades[key[q][b]]]
        changed = [q for q in ids if answers[q, a]["prompt"] != answers[q, b]["prompt"]]
        return dict(
            wins=wins, losses=losses, ties=len(ids) - len(wins) - len(losses), changed=changed
        )

    resources = {}
    effects = {}
    controls = {c["id"] for c in cases if c["group"] in ("prior", "general")}
    for size in SIZES:
        ss = [s for s in sessions if s["model"] == size]
        resources[size] = dict(
            peak_tree_mib=round(max(s["rss_bytes"] for s in ss) / MIB, 1),
            peak_server_mib=round(max(s["server_peak_bytes"] for s in ss) / MIB, 1),
            cold_ms=[s["cold_ms"] for s in ss],
        )
        previous = size + "_prior"
        final = size + "_full"
        effect = delta(final, previous)
        effect["p"] = paired(len(effect["wins"]), len(effect["losses"]))
        effect["adjusted_p"] = min(1.0, 2 * effect["p"])
        effect["positive"] = bool(
            scores[final]["full"] > scores[previous]["full"]
            and scores[final]["target"] > scores[previous]["target"]
            and not controls.intersection(effect["losses"])
        )
        effect["steps"] = {
            b: delta(size + "_" + b, size + "_" + a) for a, b in zip(PROFILES, PROFILES[1:])
        }
        effects[size] = effect
    main = ("four_plain", "four_full", "eight_plain", "eight_full")
    pairs = {b + " vs " + a: delta(b, a) for a, b in combinations(main, 2)}
    return dict(
        generations=len({id(row) for row in answers.values()}),
        distinct_replies=len(grades),
        scores=scores,
        effects=effects,
        resources=resources,
        pairs=pairs,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("mask", "report"))
    cli.add_argument("directory", type=Path)
    args = cli.parse_args()
    if args.action == "mask":
        blind(args.directory)
    else:
        print(json.dumps(stats(args.directory), indent=2))
