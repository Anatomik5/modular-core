"""Read the frozen trial 05 transcripts offline. No model, network or psutil required."""

import argparse
import json
from collections import Counter
from pathlib import Path

FINAL = Path(__file__).parent / "study05" / "final"
WRITERS = ("eight", "code7", "math7", "fourteen")
ARMS = ("base", "ungated", "qualified", "reference")


def read(directory=FINAL):
    def load(name):
        return json.loads((directory / name).read_bytes())

    masked = {item["id"]: item for item in load("blind.json")}
    cases = {}
    key = load("key.json")
    review = load("reviews.json")
    if review["adjudication"] or review["first"] != review["second"]:
        raise ValueError("Expected the two unanimous reviews from trial 05")
    grades = review["first"]
    if set(key) != set(masked) or len(masked) != 32:
        raise ValueError("Incomplete question set")
    for case in masked.values():
        case.update(answers={}, routes={})

    for writer in WRITERS:
        path = directory / f"{writer}.jsonl"
        for number, line in enumerate(path.read_bytes().splitlines(), 1):
            item = json.loads(line)
            req, reply = item["request"], item["reply"]
            q = req["id"]
            # The first file (8B) contains the full shuffled request stream.
            case = cases.setdefault(q, masked[q])
            code = key[q][writer]
            if (
                req["alias"] != writer
                or writer in case["answers"]
                or req["prompt"] != case["question"]
                or reply["text"] != case["options"][code]
                or grades[code] not in (0, 1)
            ):
                raise ValueError(f"Inconsistent transcript at {path.name}:{number}")
            case["answers"][writer] = dict(
                grade=grades[code], code=code, source=f"{path.name}:{number}", **reply
            )
            for arm in req["arms"]:
                if arm in case["routes"]:
                    raise ValueError(f"Duplicate assignment for {q} / {arm}")
                case["routes"][arm] = writer

    if set(cases) != set(masked):
        raise ValueError("Missing questions")
    for q, case in cases.items():
        if set(case["routes"]) != set(ARMS) or set(case["answers"]) != set(key[q]):
            raise ValueError(f"Incomplete transcript for {q}")
        if case["routes"]["base"] != "eight" or case["routes"]["reference"] != "fourteen":
            raise ValueError(f"Unexpected baseline for {q}")
    return cases


def compare(cases):
    def score(case, arm):
        return case["answers"][case["routes"][arm]]["grade"]

    arms = {}
    for arm in ARMS:
        writers = Counter(c["routes"][arm] for c in cases.values())
        arms[arm] = dict(correct=sum(score(c, arm) for c in cases.values()), writers=dict(writers))

    def delta(case):
        return score(case, "ungated") - score(case, "base")

    # Include diagnostic calls, but never the larger reference model.
    rescued = [
        q for q, case in cases.items()
        if not score(case, "base")
        and any(a["grade"] for w, a in case["answers"].items() if w in ("code7", "math7"))
    ]
    stream = [case["routes"]["ungated"] for case in cases.values()]
    return dict(
        questions=len(cases),
        arms=arms,
        ungated_fixes=sorted(q for q, c in cases.items() if delta(c) > 0),
        ungated_losses=sorted(q for q, c in cases.items() if delta(c) < 0),
        ungated_switches_in_question_order=sum(a != b for a, b in zip(stream, stream[1:])),
        best_recorded_without_14b=arms["base"]["correct"] + len(rescued),
        specialist_rescues=sorted(rescued),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", nargs="?", help="Show the question and all recorded replies, e.g. f05")
    args = parser.parse_args()
    cases = read()
    if args.case is None:
        print(json.dumps(compare(cases), indent=2))
        return
    if args.case not in cases:
        parser.error("Choose a question from f01 to f32")
    case = cases[args.case]
    print(args.case, case["question"])
    print("Rubric:", case["rubric"])
    for writer, answer in case["answers"].items():
        arms = [arm for arm, alias in case["routes"].items() if alias == writer]
        print(f"\n{answer['source']} | {answer['code']} | grade {answer['grade']} | "
              f"{answer['stop']} | {', '.join(arms) or 'diagnostic only'}")
        print(answer["text"])


if __name__ == "__main__":
    main()
