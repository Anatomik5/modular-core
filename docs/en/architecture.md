[Русский](../architecture.md) · **English**

[Overview](README.md)  ·  [Roadmap](roadmap.md)  ·  **Architecture**  ·  [Benchmarks](benchmarks.md)  ·  [Contributing](contributing.md)

# Architecture

```mermaid
flowchart TD
    Q["Question"] --> E{"Recognized by an exact calculator?"}
    E -->|yes| A["Answer"]
    E -->|no| S1["Model 1: program and reasoning"]
    S1 -->|agree| A
    S1 -->|disagree| S2["Model 1: long thinking"]
    S2 -->|two votes| A
    S2 -->|disagree| S3["Model 2: program and reasoning"]
    S3 --> A
```

Members never see each other's answers. One member's error therefore cannot spoil a correct solution, and agreement remains independent evidence. Truncated replies and failing programs do not vote. A tie goes to the earlier attempt.

## Where to find the code

| Path | Purpose |
|---|---|
| `modular_core/council/__init__.py` | Methods, plan and voting |
| `modular_core/council/values.py` | Reducing answers to a comparable form |
| `modular_core/council/sandbox.py` | Running model-written programs |
| `modular_core/exact/` | Exact unit conversion, percentages and time intervals |
| `modular_core/runtime/` | Running GGUF files through `llama-server` |

## Add your own part

**A model.** Add a line to `[models]` in the settings file and name its alias in the plan.

**A plan.** Attempts in one stage are compared together. The next stage starts only on disagreement.

**A method.** Add an entry to `METHODS`: instructions, a token cap and a function that reads the answer from the text.

**An exact calculator.** This is a function that takes the question and returns an answer or `None`. It is trusted completely, so it must decline whenever in doubt.

```python
from modular_core import Council, LocalModels, Step

plan = [
    Step("coder", "code", 0),
    Step("first", "reason", 0),
    Step("first", "think", 1),
]

def stock(question):
    return "12" if question == "How many fasteners are in kit K7?" else None

with LocalModels.from_toml("models.local.toml") as models:
    result = Council(models, plan, solvers={"stock": stock}).solve("...")
print(result["answer"], result["agreed"])
```

Another engine works if it has a method `complete(alias, system, prompt, max_tokens, *, temperature, seed, thinking)` that returns a dictionary with `text`, `tokens` and `stop` (`eos` or `limit`).

## Running models

One server runs at a time. It is reachable only from this computer, on a random port with a temporary key. The GPU is disabled. Before loading, the runtime checks that memory suffices for the weights plus the `workspace_mib` reserve.

On Windows this reserve is also a hard limit, and CPU use is capped at 50%. Linux and macOS have no such limits, and `threads` controls the load. Linux was tested with real models. On Windows this version has only been checked by unit tests, and it has not been run on macOS.

The [example](../../examples/models.example.toml) describes every setting and its default.
