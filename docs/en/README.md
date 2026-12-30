[Русский](../../README.md) · **English**

![Modular Core](cover.svg)

**Overview**  ·  [Roadmap](roadmap.md)  ·  [Architecture](architecture.md)  ·  [Benchmarks](benchmarks.md)  ·  [Contributing](contributing.md)

**Can small models together match a large one that does not fit on the computer?** Modular Core tests this on an ordinary CPU. A model solves the task in two ways: it reasons, and it writes a program that the computer runs. If the answers match, the work is done. If not, the model thinks longer, and then a different model joins.

> **Trial 06 result.** On 60 hidden questions the council of 4B models solved **53**, and Qwen3 14B with the same tools solved **49**. The gap may be chance (p = 0.39), so the council is not proven better. Without tools the 14B model solved 32. [Details](benchmarks.md)

## Quick start

You need Python 3.12+ and no third-party packages. These commands work without models:

```sh
git clone https://github.com/Anatomik5/modular-core.git
cd modular-core
python -m modular_core "What is 2.5% of 30?"
python -m unittest discover -s tests
```

Other questions need `llama-server` and at least one GGUF file. Copy the [example settings](../../examples/models.example.toml) to `models.local.toml` and set the paths. For Windows there is a [step-by-step guide](windows.md).

```sh
python -m modular_core "A box holds 46 cards. We remove 13 and add 5. How many are left?" --models models.local.toml
```

Progress shows who answered what. To continue an interrupted question, repeat the command: finished attempts are kept in the journal.

| Option | Effect |
|---|---|
| `--quick` | Skip the slow thinking stage |
| `--kind text` | Name the kind yourself: `text` for a long answer, `program` for a program, `compute`, `code`, `logic` or `fact` for a short one |
| `--check` | Instead of a question: make sure that every model starts |
| `--json` | Show every attempt |
| `--no-exact` | Disable the exact calculators |

If independent attempts do not agree, the program says so. In trial 06, 47 of 48 agreed answers were correct, against 6 of 12 others.

## Connect a chat program

```sh
python -m modular_core --serve --models models.local.toml
```

Set the address `http://127.0.0.1:8080/v1` and the model `modular-core` in the chat program. Any program that can use an OpenAI-compatible server will do. No key is needed, any value works. The server answers only this computer.

## Assemble your own team

Models, the order of attempts and the time limit are set in `models.local.toml`. Use any number of models, they are loaded in turn:

```toml
[models]
first = "./weights/qwen3.5-4b.gguf"
second = "./weights/gemma3-4b.gguf"
coder = "./weights/seed-coder-8b.gguf"

[council]
stages = [
    ["first:code", "first:reason"],
    ["first:think"],
    ["second:code", "second:reason"],
]
coder = "coder"        # Writes programs
run_examples = true    # Runs them on the examples in the request
minutes = 30
```

The next row of attempts starts only if the previous ones do not agree. In a [quick check](benchmarks.md#which-model-should-write-programs) Seed-Coder 8B wrote 9 functions of 20 correctly, the 4B model 4. [All settings](../../examples/models.example.toml)

## Good to know

- Comparison works for short answers. Texts and programs are written by one model, so check them yourself.
- Models are loaded in turn, so the largest one sets the memory requirement.
- Model-written programs run with limits on time, memory and modules. This guards against mistakes, not attackers.
- Thinking on a CPU can take tens of minutes.

[How it works](architecture.md) · [All trials](benchmarks.md)
