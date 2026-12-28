"""Mask replies for review, then recompute the matched-pair analysis from frozen grades."""

import argparse
from collections import Counter
import json
from math import ceil, comb
from pathlib import Path
import secrets
from statistics import median

from .trial import HERE, MIB, ORDER, build, inputs

ARMS = ("four_plain", "four_plus", "eight_plain", "eight_plus")
PAIRS = (
    ("four_plus", "eight_plain"),
    ("four_plus", "four_plain"),
    ("eight_plus", "eight_plain"),
    ("four_plain", "eight_plain"),
    ("four_plus", "eight_plus"),
    ("four_plain", "eight_plus"),
)


def write_new(path, data):
    with path.open("x", encoding="utf8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
        file.write("\n")


def replies(directory):
    cases = inputs()
    found = {}
    lines = (directory / "answers.jsonl").read_text(encoding="utf8").splitlines()
    if len(lines) != len(ARMS) * len(cases):
        raise ValueError("Incomplete comparison")
    for index, line in enumerate(lines):
        row = json.loads(line)
        block, pos = divmod(index, 24)
        alias, half = ORDER[block]
        case = cases[12 * half + pos // 2]
        enabled = bool((pos // 2 + (alias == "eight") + half + pos % 2) % 2)
        arm = alias + ("_plus" if enabled else "_plain")
        q = case["question"]
        packet = build(None, enabled, q).inspect(q)
        if (
            row["id"] != case["id"]
            or row["block"] != block
            or row["arm"] != arm
            or row["prompt"] != packet.prompt
            or row["stop"] not in ("eos", "limit")
            or not 0 <= row["tokens"] <= 96
            or not row["ms"] > 0
        ):
            raise ValueError(f"Unmatched result on line {index+1}")
        found[arm, case["id"]] = row
    return found


def mask(directory):
    data = replies(directory)
    rubrics = json.loads((HERE / "rubrics.json").read_bytes())
    batch = []
    mapping = {}
    for case in inputs():
        qid = case["id"]
        unique = sorted({data[a, qid]["text"] for a in ARMS})
        secrets.SystemRandom().shuffle(unique)
        options = {}
        for number, reply in enumerate(unique):
            code = qid + chr(97 + number)
            options[code] = reply
            for arm in ARMS:
                if data[arm, qid]["text"] == reply:
                    mapping.setdefault(qid, {})[arm] = code
        batch.append(dict(id=qid, question=case["question"], rubric=rubrics[qid], options=options))
    write_new(directory / "blind.json", sorted(batch, key=lambda row: row["id"]))
    write_new(directory / "key.json", mapping)


def paired(wins, losses):
    """Exact two-sided sign test, excluding ties."""
    n = wins + losses
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n)


def summary(directory):
    rows = replies(directory)
    key = json.loads((directory / "key.json").read_bytes())
    grades = json.loads((directory / "grades.json").read_bytes())
    if set(grades) != {v for m in key.values() for v in m.values()} or any(
        type(x) != int or x not in (0, 1) for x in grades.values()
    ):
        raise ValueError("Expected one binary score per masked answer")
    for case in inputs():
        qid = case["id"]
        for a, b in PAIRS:
            if (key[qid][a] == key[qid][b]) != (rows[a, qid]["text"] == rows[b, qid]["text"]):
                raise ValueError("Inconsistent masking")
    blocks = [json.loads((directory / f"block{n}.json").read_bytes()) for n in range(4)]
    cold = {}
    for n, block in enumerate(blocks):
        if block["block"] != n or block["alias"] != ORDER[n][0] or block["samples"] <= 0:
            raise ValueError("Invalid resource record")
        arm = block["alias"] + ("_plus" if block["modular_first_cold"] else "_plain")
        cold[arm] = block["cold_ms"]
    result = {}
    scores = {}
    groups = sorted({r["group"] for r in inputs()})
    for arm in ARMS:
        counts = Counter({g: 0 for g in groups})
        times = []
        truncations = changed = 0
        for case in inputs():
            qid = case["id"]
            row = rows[arm, qid]
            grade = grades[key[qid][arm]]
            scores[arm, qid] = grade
            counts[case["group"]] += grade
            times.append(row["ms"])
            truncations += row["stop"] == "limit"
            changed += row["prompt"] != case["question"]
        sessions = [b for b in blocks if b["alias"] == arm.split("_")[0]]
        result[arm] = dict(
            full=sum(counts.values()),
            groups=dict(counts),
            changed=changed,
            truncated=truncations,
            median_ms=round(median(times), 2),
            p95_ms=sorted(times)[ceil(0.95 * len(times)) - 1],
            cold_ms=cold[arm],
            peak_tree_mib=round(max(s["rss_bytes"] for s in sessions) / MIB, 1),
            peak_server_mib=round(max(s["server_peak_bytes"] for s in sessions) / MIB, 1),
        )
    comparisons = {}
    for a, b in PAIRS:
        diff = {q: scores[a, q] - scores[b, q] for q in key}
        wins = sorted(q for q in diff if diff[q] > 0)
        losses = sorted(q for q in diff if diff[q] < 0)
        comparisons[f"{a} vs {b}"] = dict(
            wins=wins,
            losses=losses,
            ties=len(diff) - len(wins) - len(losses),
            p=paired(len(wins), len(losses)),
        )
    small, big = result["four_plus"], result["eight_plain"]
    gates = dict(
        total=small["full"] >= big["full"],
        general=small["groups"]["general"] >= big["groups"]["general"],
        memory=small["peak_tree_mib"] <= 0.75 * big["peak_tree_mib"],
        latency=small["median_ms"] <= big["median_ms"],
    )
    return dict(arms=result, pairs=comparisons, gates=gates, replicate=all(gates.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["mask", "report"])
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.action == "mask":
        mask(args.directory)
    else:
        print(json.dumps(summary(args.directory), indent=2))
