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
| `unittest` | 44 tests exercise the components without running a language model. |

The built-in rules cover short English and Russian requests. The four documentation languages are independent of routing support.

## What works today

- **Swappable modules.** Register a function through the [module interface](modules.md). Examples cover calculations, dates, local inventory and two sensors.
- **Traceable inputs.** Inspect which records reached the writer, which failed and which conflicted. Add SQLite storage when you need persistence.
- **Local inference.** The Windows adapter keeps one server active per Python interpreter. [Run a GGUF model](architecture.md).

## What changed with modules?

On 24 fresh tasks, fully correct answers rose **from 3 to 10 for 4B** and **from 9 to 17 for 8B**. A plus sign marks the modular configurations.

![Four configurations compared](trial01.svg)

Median latency for 4B with modules was 54% lower than for standalone 8B. The observed peak memory of the 4B sessions was 41% lower. A one-answer lead does not establish superiority. [Tasks, scores and limitations](benchmarks.md).

## What comes next

A calendar result misled both writers on an inclusive date range. The next step is to check applicability before calling a tool and repeat the comparison on fresh cases. [Roadmap](roadmap.md).
