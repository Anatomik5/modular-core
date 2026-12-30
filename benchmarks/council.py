"""Record independent attempts once, then replay any council policy over them offline.

python -m benchmarks.council run dev four=/path/a.gguf --server /path/llama-server
python -m benchmarks.council score dev
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
from pathlib import Path
import socket
import subprocess
import threading
import time
from urllib import request

from modular_core.council import METHODS, Step, vote
from modular_core.council.values import canon, same

HERE = Path(__file__).parent
_OPEN = request.build_opener(request.ProxyHandler({}))


def place(split):
    """dev and final belong to trial 06. Others name their folder, as in study07/short."""
    return HERE / (split if "/" in split else f"study06/{split}")


def tasks(split):
    return json.loads(place(split).with_suffix(".json").read_text("utf-8"))


def correct(task, value):
    accepted = task["answer"] if isinstance(task["answer"], list) else [task["answer"]]
    return any(same(canon(a), value) for a in accepted)


def _call(port, payload=None):
    url = f"http://127.0.0.1:{port}" + ("/v1/chat/completions" if payload else "/health")
    data = json.dumps(payload).encode() if payload else None
    req = request.Request(url, data, {"Content-Type": "application/json"})
    with _OPEN.open(req, timeout=3600 if payload else 2) as response:
        return json.load(response)


@contextmanager
def serve(server, model, slots, context):
    """Start one server with several parallel slots and yield its port."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    command = [server, "-m", model, "--host", "127.0.0.1", "--port", str(port), "-t", "4"]
    command += ["-np", str(slots), "-c", str(slots * context), "--offline", "--jinja"]
    command += ["--no-webui", "--cache-ram", "0"]
    process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        while True:
            try:
                _call(port)
                break
            except OSError:
                if process.poll() is not None:
                    raise RuntimeError("Server exited") from None
                time.sleep(0.5)
        yield port
    finally:
        process.terminate()
        process.wait()


def run(split, alias, model, server, methods, slots, seed, temperature, disputed=False):
    """Methods: reason, code, think (reason with the model's own thinking mode)."""
    path = place(split) / f"{alias}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if path.exists():
        for line in path.read_text("utf-8").splitlines():
            r = json.loads(line)
            done.add((r["id"], r["method"], r["seed"]))
    items = tasks(split)
    if disputed:  # Escalation: only where this model's first two attempts do not agree.
        table = load(split)
        first = [table[alias, m, 36] for m in ("reason", "code")]
        items = [t for t in items if not same(*(rows[t["id"]]["value"] for rows in first))]
    jobs = [(t, m) for m in methods for t in items if (t["id"], m, seed) not in done]
    if not jobs:
        return
    context = max(METHODS[m].cap for m in methods) + 1024
    lock = threading.Lock()
    with serve(server, model, slots, context) as port:

        def attempt(job):
            task, method = job
            how = METHODS[method]
            started = time.monotonic()
            data = _call(port, dict(
                messages=[
                    dict(role="system", content=how.system),
                    dict(role="user", content=task["question"]),
                ],
                max_tokens=how.cap,
                temperature=temperature,
                seed=seed,
                chat_template_kwargs=dict(enable_thinking=how.thinking),
            ))
            choice = data["choices"][0]
            row = dict(
                id=task["id"], alias=alias, method=method, seed=seed, temperature=temperature,
                text=choice["message"]["content"] or "",
                thought_chars=len(choice["message"].get("reasoning_content") or ""),
                tokens=data["usage"]["completion_tokens"],
                stop="eos" if choice["finish_reason"] == "stop" else "limit",
                seconds=round(time.monotonic() - started, 1),
            )
            result = vote(Step(alias, method), row)
            row.update(value=result.value, status=result.status)
            with lock, path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")

        with ThreadPoolExecutor(slots) as pool:
            list(pool.map(attempt, jobs))


def load(split):
    """{(alias, method, seed): {task id: row}}"""
    table = {}
    for path in sorted(place(split).glob("*.jsonl")):
        for line in path.read_text("utf-8").splitlines():
            r = json.loads(line)
            table.setdefault((r["alias"], r["method"], r["seed"]), {})[r["id"]] = r
    return table


def score(split):
    items = tasks(split)
    groups = list(dict.fromkeys(t["group"] for t in items))
    for key, rows in load(split).items():
        seen = [t for t in items if t["id"] in rows]
        ok = {t["id"] for t in seen if correct(t, rows[t["id"]]["value"])}
        by = " ".join(
            f"{g}={sum(t['id'] in ok for t in seen if t['group'] == g)}" for g in groups
        )
        silent = sum(r["value"] is None for r in rows.values())
        tokens = sum(r["tokens"] for r in rows.values()) / len(rows)
        print(f"{'/'.join(map(str, key)):24} {len(ok)}/{len(seen)}  {by}"
              f"  silent={silent} tokens={tokens:.0f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "score"])
    parser.add_argument("split", help="dev, final or study07/short")
    parser.add_argument("models", nargs="*", help="alias=path.gguf")
    parser.add_argument("--server")
    parser.add_argument("--methods", default="reason,code")
    parser.add_argument("--slots", type=int, default=4)
    parser.add_argument("--seed", type=int, default=36)
    parser.add_argument("--temperature", type=float, default=0)
    parser.add_argument("--disputed", action="store_true")
    args = parser.parse_args()
    if args.action == "score":
        return score(args.split)
    for item in args.models:
        alias, model = item.split("=", 1)
        run(args.split, alias, model, args.server, args.methods.split(","), args.slots,
            args.seed, args.temperature, args.disputed)


if __name__ == "__main__":
    main()
