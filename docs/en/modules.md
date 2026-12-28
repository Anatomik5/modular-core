[Русский](../modules.md) · **English** · [Deutsch](../de/modules.md) · [简体中文](../zh-CN/modules.md)

[Overview](README.md)  ·  [Roadmap](roadmap.md)  ·  [Architecture](architecture.md)  ·  **Modules**  ·  [Benchmarks](benchmarks.md)  ·  [Contributing](contributing.md)

# Connecting modules

This lookup handles a single exact question. Removing the function restores the original prompt without any changes to the core.

```python
import json
from modular_core import Pipeline, Result

def stock(question):
    if question == "How many fasteners are in kit K7?":
        return Result("fact", "kit.fasteners", "12", "K7 / inventory")

app = Pipeline(tools=False)
app.hub.mount("stock", stock)
query = "How many fasteners are in kit K7?"
packet = app.inspect(query).packet
assert json.loads(packet.records[0])["value"] == "12"
app.hub.remove("stock")
assert app.inspect(query).prompt == query
```

## Provider contract

Use `mount` to register a trusted function taking a string and returning a `Result`, a dictionary matching the [schema](../expert-result-v1.schema.json) or `None` when it has no data. The host assigns the source name. Providers run with host permissions.

| Field | Meaning |
|---|---|
| `kind` | `fact`, `calculation`, `observation` or `inference` |
| `key` | Meaning of the value, such as `image.mean`. Shared keys trigger conflict checks. |
| `value` | String up to 100 UTF-8 bytes |
| `basis` | Source or method, up to 200 UTF-8 bytes |
| `confidence` | Between 0 and 1, or `None` if unknown |
| `vector` | Optional Python attachment describing its vector space. Excluded from JSON. |

Names and keys start with a lowercase ASCII letter. Remaining characters may be lowercase ASCII letters, digits, dots, hyphens or underscores. Maximum length is 31 characters. The default `tools` provider occupies one of 12 slots. `Pipeline(tools=False)` leaves all 12 available.

## Image and touch

The [sensor example](../../examples/sensors.py) measures mean brightness from single-channel 8-bit pixels. Object recognition would require a separate provider.

One finger simulation step updates temperature, load and adaptation. All scales are dimensionless. The assigned deviation cost is `t² + 0.5 × load²`. Intensity equals contact force. Unpleasantness and pain are unknown. The signals cannot establish subjective experience or human health outcomes. Replace an old observation when the state changes.

## Another backend

Pass an object implementing `complete(alias, system, prompt, max_tokens=96)` to `Pipeline(models=...)`. Return a dictionary with a `text` string and a `stop` value of `eos` or `limit`. Only completed responses qualify as plans. Select the planner via `planner` and switch writers with `answer(question, writer="...")`. Check offline operation, unloading and resource limits for each backend.

For `Packet.vectors([space])`, the weight and engine fingerprints, dimension and extraction method must match. The default text backend does not consume vectors.

## Three optional specialists

Add `--specialists` to the standard configuration to register three local functions. Record inspection works without weights. This flag is incompatible with `--plain`.

```sh
python -m modular_core "Convert 9 KiB to bytes." --specialists
python -m modular_core "Increase 80 by 15%." --specialists
python -m modular_core "How many minutes between 08:40 and 10:12?" --specialists
```

Conversions cover metric length and mass, time and binary storage units. Percentages cover a portion of a number, increases, decreases and relative change. Overnight intervals require explicit wording. Operands are nonnegative. The rules recognize a limited set of Russian and English phrasings. Unmatched input returns `None`. Inspect `packet.records` to see whether the writer received a hint.

```python
from modular_core import Pipeline
from modular_core.experts.specialists import install

app = Pipeline()
install(app.hub)
packet = app.inspect("Increase 80 by 15%.").packet
assert len(packet.records) == 1
app.hub.remove("percentages")
assert not app.inspect("Increase 80 by 15%.").packet.records
```

## Natural phrasing and result checks

Create a `GuidedPipeline` in your application or run the example below. Without `--models` the command shows the candidate task, bound arguments and specialist record. Add `--models models.local.toml --writer writer` to run a local model.

```sh
python -m modular_core.guided "How many centimeters are in a roll of 3.4 m of fabric?"
```

`SemanticRouter` uses words and context to choose a task family. `ArgumentExtractor` assigns numbers and units to roles and sends a short request to an existing solver. Both use English and Russian rules. Ambiguous requests can yield no record.

```python
from modular_core.guided import GuidedPipeline

app = GuidedPipeline()
request = app.inspect("How many centimeters are in a roll of 3.4 m of fabric?")
assert request.decision["guidance"]["route"] == "units"
check = app.verify(request, "34 cm")
assert check["status"] == "corrected" and "340 cm" in check["text"]
```

`AnswerVerifier` compares the stated number with a single reproducible calculation. On a clear conflict it returns the calculation (`corrected`). `supported` means the result matches, `uncertain` marks an ambiguous claim and `abstain` means there is insufficient evidence. These three statuses preserve the text. The check covers neither the full explanation nor the interpretation of the question.

`answer()` retains the original reply in `raw_text`, the final answer in `text` and the decision and reason in `verification`. Supply your own `router`, `extractor` or `verifier` independently. Use `GuidedPipeline(verifier=None)` to disable verification. Existing `Pipeline` applications keep their behavior.

## Consulting smaller models

Copy the [example configuration](../../examples/models.example.toml) to `models.local.toml` and edit the local paths. Interactive mode needs `writer` plus your selected `reasoner` and `coder`. Without a configuration the command only shows the plan.

```sh
python -m modular_core.ensemble "Why do shadows change length during the day?"
python -m modular_core.ensemble "Why do shadows change length during the day?" --models models.local.toml
```

`Ensemble` checks the tools first. An existing record or conflict skips consultation. Otherwise `select` ranks specialists by keyword matches, cost and registration order. `--budget 0` disables consultation, `1` is the default and `2` allows two unit-cost sources. One server loads models sequentially.

```python
from modular_core.ensemble import Ensemble
from modular_core.guided import GuidedPipeline

app = Ensemble()
q = "Why do shadows change length during the day?"
job, = app.plan(q)
assert job.alias == "reasoner"
assert app.remember(job, {"text": "Consider the angle of sunlight.", "stop": "eos"})
assert not app.pending(q)
assert app.inspect(q).decision["ensemble"]["delivered"] == ["reasoner"]
app.buffer.clear()
assert app.inspect(q).prompt == GuidedPipeline().inspect(q).prompt
```

A short hypothesis crosses the bus as `inference`. Format checks limit context size but cannot guarantee accuracy. Hidden states are not exchanged. `AdviceBuffer` keeps up to 256 records for one session. An identical question can reuse a stored suggestion. Change `revision` or clear the buffer when replacing weights. Keep separate buffers per user.

## Qualifying a specialist

`QualifiedPipeline` selects a single writer before generation. Ambiguous requests and domains without qualified candidates stay with the base. Models load sequentially. Inspect the route without weights.

```sh
python -m modular_core.qualified "What does Python print(1+2) output?" --profile benchmarks/study05/profile.json
```

To generate, add `--models models.local.toml` and set the [local paths](../../examples/models.example.toml). The trial 05 profile admits only `eight`. SHA-256 checks bind the grades to specific weights. Requalify after changing a model.

For each domain, compare every candidate to the base on the same eight questions in the same order. Admission requires five correct, a gain of at least two and at most one lost base success. Highest score wins, then fewer losses, lower measured memory and alias. This example uses synthetic grades.

```python
from modular_core.qualified import QualifiedPipeline, qualify

profile = qualify(
    base="general",
    peaks={"general": 4600, "specialist": 4300},
    budget_mib=7500,
    scores={"code": {
        "general":    [1, 0, 0, 1, 0, 0, 1, 0],
        "specialist": [1, 1, 0, 1, 1, 0, 1, 0],
    }},
)
pipeline = QualifiedPipeline(profile)
assert pipeline.route("Python: print(len([]))").alias == "specialist"
assert pipeline.route("Why is the sky blue?").alias == "general"
```

Measured peaks guide admission. Windows enforces process limits. Rules recognize domains. Supply custom predicates via the `roles` mapping. Keep final test cases out of selection.
