[Русский](../../README.md) · **English** · [Deutsch](../de/README.md) · [简体中文](../zh-CN/README.md)

![Modular Core](cover.svg)

**Overview**  ·  [Roadmap](roadmap.md)  ·  [Architecture](architecture.md)  ·  [Modules](modules.md)  ·  [Benchmarks](benchmarks.md)  ·  [Contributing](contributing.md)

**Can a laptop match a larger model on the tasks you care about?** Modular Core lets you test that question. A small language model writes the answer. Separate modules handle calculations, lookups and sensor data. When a task needs more than one language model, the local runtime loads them in turn.

## Quick start

Run these commands from the repository root with Python 3.12+. They use the standard library and work offline without model weights.

```sh
python -m modular_core "Sum the even values in [7, 12, 4, 5]."
python -m examples.sensors
python -m unittest discover -s tests
```

| Command | What to look for |
|---|---|
| `modular_core` | The record contains `16`. Inspect the selected operation and its basis before calling a model. |
| `examples.sensors` | The grayscale sample has a mean of `0.500`. Unplugging the simulated finger leaves only the image observation. |
| `unittest` | 82 tests exercise the components without running a language model. |

The built-in rules cover short English and Russian requests. The four documentation languages are independent of routing support.

## What works today

- **Swappable modules.** Register a function through the [module interface](modules.md). Examples cover calculations, dates, local inventory and two sensors.
- **Traceable inputs.** Inspect which records reached the writer, which failed and which conflicted. Add SQLite storage when you need persistence.
- **Local inference.** The Windows adapter keeps one server active per Python interpreter. [Run a GGUF model](architecture.md).

## Can an 8B with specialists beat 14B?

On 32 new questions **qualified 8B scored 18/32 and standalone 14B scored 19/32**. Neither specialist qualified, so 8B wrote every answer. Ungated dispatch scored 14/32. The library contains nominally 8B + 7B + 7B, with one active writer per request.

![One writer per question · 32 new tasks](qualified.svg)

[Detailed results](benchmarks.md) · [QualifiedPipeline](modules.md)

## Inspect the route

```sh
python -m modular_core.qualified "What does Python print(len([])) output?" --profile benchmarks/study05/profile.json
```

Inspect the decision without loading weights. Add `--models models.local.toml` to generate. [Setup](modules.md) · [Roadmap](roadmap.md)
