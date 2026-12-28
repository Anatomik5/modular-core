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
