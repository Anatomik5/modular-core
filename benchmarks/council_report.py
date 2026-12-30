"""Replay fixed council policies over recorded attempts and compare them pairwise.

python -m benchmarks.council_report dev
"""

import argparse
from math import comb

from modular_core.council import Vote, tally

from .council import correct, load, tasks

# Attempts in voting order, grouped by stage. A stage opens only without agreement.
# A tie goes to the earliest attempt. The program is first for every system alike.
POLICIES = {
    "4B reason": [["four/reason/36"]],
    "4B program": [["four/code/36"]],
    "4B both": [["four/code/36", "four/reason/36"]],
    "4B both + think": [["four/code/36", "four/reason/36"], ["four/think/36"]],
    "4B both + Gemma": [
        ["four/code/36", "four/reason/36"], ["gemma/code/36", "gemma/reason/36"]
    ],
    "4B both + think + Gemma": [
        ["four/code/36", "four/reason/36"], ["four/think/36"], ["gemma/code/36", "gemma/reason/36"]
    ],
    "14B reason": [["fourteen/reason/36"]],
    "14B program": [["fourteen/code/36"]],
    "14B both": [["fourteen/code/36", "fourteen/reason/36"]],
}


def replay(stages, table, task):
    """Return (answer, agreed, attempts used), or None if a needed attempt is missing."""
    votes = []
    for stage in stages:
        for name in stage:
            row = table.get(name, {}).get(task["id"])
            if row is None:
                return None
            votes.append(Vote(row["alias"], row["method"], row["value"], row["status"]))
        value, support = tally(votes)
        if support >= 2:
            break
    return value, support >= 2, len(votes)


def sign_test(wins, losses):
    n = wins + losses
    return min(1, 2 * sum(comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n)


def report(split, against=("14B both", "14B program", "14B reason", "4B both")):
    items = tasks(split)
    table = {"/".join(map(str, k)): v for k, v in load(split).items()}
    groups = list(dict.fromkeys(t["group"] for t in items))
    grades = {}
    for name, stages in POLICIES.items():
        results = {t["id"]: replay(stages, table, t) for t in items}
        missing = sum(r is None for r in results.values())
        if missing:
            print(f"{name:26} incomplete, {missing} tasks missing")
            continue
        grade = grades[name] = {t["id"]: correct(t, results[t["id"]][0]) for t in items}
        agreed = [i for i, r in results.items() if r[1]]
        by = " ".join(f"{g}={sum(grade[t['id']] for t in items if t['group'] == g)}" for g in groups)
        print(f"{name:26} {sum(grade.values())}/{len(items)}  {by}  "
              f"agreed={sum(grade[i] for i in agreed)}/{len(agreed)}")
    print()
    for name in grades:
        for other in against:
            if name == other or other not in grades or name.startswith("14B"):
                continue
            wins = sum(grades[name][i] > grades[other][i] for i in grades[name])
            losses = sum(grades[name][i] < grades[other][i] for i in grades[name])
            print(f"{name} vs {other}: +{wins} -{losses} p={sign_test(wins, losses):.3f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", help="dev, final or study07/short")
    report(parser.parse_args().split)
