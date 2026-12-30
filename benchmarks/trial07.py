"""Trial 07: does sorting save work, and what improves long answers: a reviewer or a test run?

python -m benchmarks.trial07 sort --server S four=a.gguf
python -m benchmarks.trial07 long_dev|long_final --server S four=a.gguf gemma=b.gguf
python -m benchmarks.trial07 report

The answers were recorded at commit 2d039cc. Later the product changed because of this trial:
sorting became two-way and the thinking repair was dropped. Part A was stopped unfinished.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import threading

from modular_core.assistant import SORT
from modular_core.council import sandbox
from modular_core.team import KINDS
from modular_core.writing import compose

from . import council
from .council_report import replay, sign_test

HERE = council.HERE / "study07"
BOTH, THINK = ["four/code/36", "four/reason/36"], ["four/think/36"]
SECOND = ["gemma/code/36", "gemma/reason/36"]
GENERAL = [BOTH, THINK, SECOND]
ROUTES = {"code": [BOTH, SECOND, THINK], "fact": [BOTH, SECOND, THINK]}
KIND_OF = dict(math="compute", counting="compute", time="compute", logic="logic", code="code",
               general="fact", function="text", text="text")


def rows(name):
    path = HERE / f"{name}.jsonl"
    if not path.exists():
        return {}
    found = map(json.loads, path.read_text("utf-8").splitlines())
    return {(r["id"], r["label"]): r for r in found}


def batch(name, server, model, jobs, slots=4):
    """Each job is (id, label, system, prompt, cap, thinking). Finished ones are skipped."""
    done, lock = rows(name), threading.Lock()
    jobs = [j for j in jobs if (j[0], j[1]) not in done]
    if not jobs:
        return
    # Room for the request, a full draft and remarks besides the reply.
    context = max(j[4] for j in jobs) + 4608
    with council.serve(server, model, slots, context) as port:

        def attempt(job):
            key, label, system, prompt, cap, thinking = job
            data = council._call(port, dict(
                messages=[dict(role="system", content=system), dict(role="user", content=prompt)],
                max_tokens=cap, temperature=0, seed=36,
                chat_template_kwargs=dict(enable_thinking=thinking),
            ))
            choice = data["choices"][0]
            row = dict(
                id=key, label=label, text=choice["message"]["content"] or "",
                tokens=data["usage"]["completion_tokens"],
                stop="eos" if choice["finish_reason"] == "stop" else "limit",
            )
            with lock, (HERE / f"{name}.jsonl").open("a", encoding="utf-8") as file:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")

        with ThreadPoolExecutor(slots) as pool:
            list(pool.map(attempt, jobs))


def sort(server, models):
    items = council.tasks("study07/short") + council.tasks("study07/long_final")
    batch("sort", server, models["four"], [(t["id"], "sort", SORT, t["question"], 16, False) for t in items])


class Recorder:
    """Has the `complete` of a model pool. Replays recorded replies and notes missing ones."""

    def __init__(self, split):
        self.replies = rows(split)
        self.missing = {}

    def complete(self, alias, system, prompt, max_tokens, thinking=False):
        parts = [alias, system, prompt, max_tokens] + [True] * thinking
        key = hashlib.sha256(json.dumps(parts).encode()).hexdigest()
        if row := self.replies.get((key, alias)):
            return row
        self.missing.setdefault(alias, {})[key] = (
            key, alias, system, prompt, max_tokens, thinking
        )
        raise RuntimeError("not recorded yet")


# Every arm uses the product code, so the trial measures exactly what ships.
ARMS = {
    "draft": dict(),
    "review by gemma": dict(reviewer="gemma"),
    "review by four": dict(reviewer="four"),
    "test run": dict(examples=True),
}


def write(split, server, models):
    """Request whatever replies the arms still miss until all of them can be replayed."""
    items = council.tasks(f"study07/{split}")
    while True:
        recorder = Recorder(split)
        for task in items:
            for options in ARMS.values():
                compose(recorder, task["question"], "four", **options)
        if not recorder.missing:
            return
        for alias, jobs in recorder.missing.items():
            batch(split, server, models[alias], list(jobs.values()))


_RUNNER = """import json, sys
data = json.load(sys.stdin)
space = {"__name__": "answer"}
if data["group"] == "function":
    exec(data["code"], space)
    exec(data["check"], space)
else:
    exec(data["check"], space)
    problems = space["check"](data["text"])
    if problems:
        sys.exit("; ".join(map(str, problems)))
"""


def grade(task, text):
    """Return None if every requirement is met, otherwise the reason."""
    code = None
    if task["group"] == "function":
        name = re.search(r"\bdef\s+(\w+)|`(\w+)\(", task["question"])
        blocks = sandbox._BLOCK.findall(text) or [text]
        wanted = (name[1] or name[2]) if name else ""
        code = next((b for b in blocks if f"def {wanted}" in b), blocks[-1])
        if reason := sandbox.check(code, sandbox.LIBRARY):
            return f"refused: {reason}"
    data = json.dumps(dict(group=task["group"], check=task["check"], text=text, code=code))
    with tempfile.TemporaryDirectory() as folder:
        try:
            done = subprocess.run(
                [sys.executable, "-I", "-S", "-B", "-X", "utf8", "-c", _RUNNER],
                input=data, text=True, encoding="utf-8", capture_output=True, cwd=folder, env={},
                timeout=20, preexec_fn=sandbox._limits(10),
            )
        except subprocess.TimeoutExpired:
            return "timeout"
    if not done.returncode:
        return None
    return (done.stderr.strip().splitlines() or ["failed"])[-1][:300]


def compare(name, new, old):
    wins, losses = sum(new[i] > old[i] for i in new), sum(new[i] < old[i] for i in new)
    print(f"{name}: +{wins} -{losses} p={sign_test(wins, losses):.3f}")


def report_long(split, verbose=False):
    items, recorder = council.tasks(f"study07/{split}"), Recorder(split)
    grades = {}
    for arm, options in ARMS.items():
        made = {t["id"]: compose(recorder, t["question"], "four", **options) for t in items}
        if recorder.missing:
            return print("incomplete")
        reasons = {t["id"]: grade(t, made[t["id"]]["answer"] or "") for t in items}
        grades[arm] = {i: r is None for i, r in reasons.items()}
        by = " ".join(
            f"{g}={sum(grades[arm][t['id']] for t in items if t['group'] == g)}"
            for g in ("function", "text")
        )
        changed = sum(m["revised"] for m in made.values())
        refused = sum((r or "").startswith("refused") for r in reasons.values())
        print(f"{arm:18}{sum(grades[arm].values())}/{len(items)}  {by}"
              f"  revised={changed} refused={refused}")
        if verbose:
            print(*(f"   {i}: {r}" for i, r in reasons.items() if r), sep="\n")
    for arm in list(ARMS)[1:]:
        compare(f"{arm} vs draft", grades[arm], grades["draft"])


def report_short():
    items = council.tasks("study07/short")
    table = {"/".join(map(str, k)): v for k, v in council.load("study07/short").items()}
    kinds = {}
    for (key, _), row in rows("sort").items():
        words = re.findall("[a-z]+", row["text"].lower())
        kinds[key] = words[0] if words and words[0] in KINDS else None
    every = items + council.tasks("study07/long_final")
    wrong = [(KIND_OF[t["group"]], kinds[t["id"]]) for t in every
             if kinds[t["id"]] != KIND_OF[t["group"]]]
    print(f"sorted correctly {len(every) - len(wrong)}/{len(every)}, expected and given: {wrong}")
    if any(name not in table or len(table[name]) < len(items) for stage in GENERAL for name in stage):
        return print("routes: not measured, the run was stopped")
    grades, spent = {}, {}
    for name in ("general", "routed"):
        grades[name], spent[name], agreed = {}, 0, []
        for t in items:
            stages = ROUTES.get(kinds[t["id"]], GENERAL) if name == "routed" else GENERAL
            value, sure, used = replay(stages, table, t)
            grades[name][t["id"]] = council.correct(t, value)
            names = [n for stage in stages for n in stage][:used]
            spent[name] += sum(table[n][t["id"]]["tokens"] for n in names)
            if sure:
                agreed.append(grades[name][t["id"]])
        print(f"{name:10}{sum(grades[name].values())}/{len(items)}  "
              f"agreed={sum(agreed)}/{len(agreed)}  tokens={spent[name] / len(items):.0f}")
    compare("routed vs general", grades["routed"], grades["general"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["sort", "long_dev", "long_final", "report", "report_dev"])
    parser.add_argument("models", nargs="*", help="alias=path.gguf")
    parser.add_argument("--server")
    args = parser.parse_args()
    models = dict(m.split("=", 1) for m in args.models)
    if args.action == "sort":
        sort(args.server, models)
    elif args.action.startswith("long"):
        write(args.action, args.server, models)
    elif args.action == "report_dev":
        report_long("long_dev", verbose=True)
    else:
        report_short()
        print()
        report_long("long_final")


if __name__ == "__main__":
    main()
