[Русский](../../README.md) · **English** · [Deutsch](../de/README.md) · [简体中文](../zh-CN/README.md)

![Modular Core](cover.svg)

**Overview**  ·  [Roadmap](roadmap.md)  ·  [Architecture](architecture.md)  ·  [Modules](modules.md)  ·  [Benchmarks](benchmarks.md)  ·  [Contributing](contributing.md)

**Can a laptop match a larger language model by handing some tasks to specialists?** Modular Core is a Python testbed for that question. In one design, a writer gets calculations and observations from plug-in functions. In another, a router chooses one local model for each request. The runtime loads models in sequence to limit peak memory use.

> **Verdict for 0.4.0 · Research on model routing is on hold.** Qwen3 8B alone solved 18 of 32 final tasks. With specialist screening the score stayed at 18/32. Without screening it fell to 14/32. Qwen3 14B solved 19/32. Neural specialists showed no advantage here.

![Correct answers out of 32, median time and peak memory for four configurations](qualified.svg)

_Timing covers warm requests and excludes model loading and switching. The 14B weights used heavier quantization. All runs used the CPU._

Neither Qwen2.5 7B specialist passed the screen. The 8B model therefore wrote all 32 answers in the screened setup. Peak working set was 17% lower than 14B and identical to standalone 8B. “22B” adds up the nominal sizes of the three models on disk. Only one wrote each reply.

**Where did modules help?** In trial 03, calculation tools and verification raised the 4B score from 19 to 25 out of 32. In trial 04, advice from two small language models lowered it from 23 to 19 out of 48. The trials used different questions. [All five trials and the V40 archive](benchmarks.md) · [How the core works](architecture.md)

## Check the results without weights

Download the repository or run the commands below with Python 3.12+. The first Python command recounts the scores from the logs. The second shows one question, its rubric, all recorded replies and their grades.

```sh
git clone https://github.com/Anatomik5/modular-core.git
cd modular-core
python -m benchmarks.inspect05
python -m benchmarks.inspect05 f05
```

On SQLite question **f05**, the coding specialist got `5, 2` right. Both larger models returned `8, 5`. This was the only 8B error a specialist corrected. Even knowing the grades in advance, picking the best recorded reply from 8B and the two specialists would score **19/32**. This bound applies only to the available replies and their recorded grades.

[Protocol](../../benchmarks/study05/protocol.md) · [Raw replies and grades](../../benchmarks/study05/final/) · [Recount code](../../benchmarks/inspect05.py) · [Decision criteria](roadmap.md)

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

## Inspect the route

```sh
python -m modular_core.qualified "What does Python print(len([])) output?" --profile benchmarks/study05/profile.json
```

Inspect the decision without loading weights. Add `--models models.local.toml` to generate. [Setup](modules.md) · [Roadmap](roadmap.md)
