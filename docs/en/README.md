[Русский](../../README.md) · **English**

![Modular Core](cover.svg)

**Overview**  ·  [Roadmap](roadmap.md)  ·  [Architecture](architecture.md)  ·  [Benchmarks](benchmarks.md)  ·  [Contributing](contributing.md)

**Can small models together match a large one that does not fit on the computer?** Modular Core tests this on an ordinary CPU. A model solves the task in two ways: it reasons, and it writes a program that the computer runs. If the answers match, the work is done. If not, the model thinks longer, and then a different model joins.

> **Trial 06 is running.** A council of 4B models is compared with Qwen3 14B given the same tools. The [rules](../../benchmarks/study06/protocol.md) were fixed before the 60 hidden questions were run.

## Quick start

You need Python 3.12+ and no third-party packages. These commands work without models:

```sh
git clone https://github.com/Anatomik5/modular-core.git
cd modular-core
python -m modular_core "What is 2.5% of 30?"
python -m unittest discover -s tests
```

Other questions need `llama-server` and at least one GGUF file. Copy the [example settings](../../examples/models.example.toml) to `models.local.toml` and set the paths.

```sh
python -m modular_core "A box holds 46 cards. We remove 13 and add 5. How many are left?" --models models.local.toml
```

| Option | Effect |
|---|---|
| `--second second` | Call a second model if the first stays undecided |
| `--quick` | Skip the slow thinking stage |
| `--no-exact` | Disable the exact calculators |

`agreed` tells whether independent attempts matched. Check the answer yourself when it is `false`. `votes` shows who answered what, and how.

## Good to know

- Ask questions with one short, checkable answer. Comparing answers does not work for long texts.
- Models are loaded in turn, so the largest one sets the memory requirement.
- Model-written programs run with limits on time, memory and modules. This guards against mistakes, not attackers.
- Thinking on a CPU can take tens of minutes.

[How it works](architecture.md) · [All trials](benchmarks.md)
