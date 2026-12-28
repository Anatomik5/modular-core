[Русский](../../benchmarks/README.md) · **English** · [Deutsch](../de/benchmarks.md) · [简体中文](../zh-CN/benchmarks.md)

[Overview](README.md)  ·  [Roadmap](roadmap.md)  ·  [Architecture](architecture.md)  ·  [Modules](modules.md)  ·  **Benchmarks**  ·  [Contributing](contributing.md)

# Trial 01 · Four configurations

[Protocol](../../benchmarks/protocol.md) · [Questions](../../benchmarks/questions.json) · [Rubrics](../../benchmarks/rubrics.json) · [Replies](../../benchmarks/study01/answers.jsonl) · [All comparisons](../../benchmarks/study01/summary.json)

![Trial 01 · Four configurations](trial01.svg)

| Mode | Full /24 | Calc | Boundary | General | Dual | Median | p95 | Cold |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 4B | 3 | 0 | 1 | 2 | 0 | 7.95 | 14.31 | 5.61 |
| 4B + | 10 | 5 | 0 | 2 | 3 | 9.61 | 14.91 | 5.49 |
| 8B | 9 | 2 | 4 | 2 | 1 | 20.94 | 37.78 | 9.96 |
| 8B + | 17 | 6 | 3 | 2 | 6 | 24.18 | 39.84 | 13.06 |

A plus sign marks modules. Each category has six tasks. Times are in seconds. Median and p95 cover context assembly, sensor processing, local transport and generation for 24 warm requests. Cold time is one separate request including server launch, without flushing the OS file cache.

## Findings

- **4B with modules vs standalone 8B.** Seven wins, six losses and 11 ties. Exact two-sided sign test p = 1.00. The predefined screen warrants a larger replication. Neither superiority nor equivalence is established.
- **Within each writer.** Modules fixed eight replies and lost one for 4B, fixed nine and lost one for 8B. Both originally counted six days from April 28 through May 3 inclusive. Both then followed the calendar record of five days, which excluded the first date.
- **Joint signals.** Both modes received pixels, force and the brightness formula. Modules supplied mean brightness and intensity equal to force. On q19, 4B received 0.631 and 0.600 correctly and still chose the smaller value. This measures use of numbers in text. It provides no evidence of subjective experience.
- **General questions.** All six inputs remained unchanged. Each writer repeated its own answers verbatim. These are short independent requests without chat history.

## Conditions and limitations

The largest sampled sum of process working sets was 2748.9 MiB for Qwen3.5 4B and 4656.8 MiB for Qwen3 8B. Windows reported server-only peaks of 2691.7 and 4599.4 MiB. Samples taken with a 50 ms pause between polls include weights, launcher and host. Shared pages can be counted twice and short peaks missed. Modes alternated on one server, so memory figures apply to each writer as a whole.

There were 24 new English and Russian tasks, 96 separate generations, a 96-token cap, up to 50% CPU, no GPU and no neural planner. Three replies hit the cap. Full credit required a correct result, all requested parts and no material reasoning errors. Two independent masked reviews agreed on 70 of 74 distinct replies. Four disagreements were settled before decoding. Using each initial review separately gives 12 vs 10 or 10 vs 10 for 4B+ vs 8B. This was an internal evaluation without external validation. The disclosed questions are now regression cases.

To recompute from the repository root, use `psutil` (tested with 7.1.0). No weights required. [Reviews and adjudication](../../benchmarks/study01/reviews.json).

```sh
python -m benchmarks.evaluate report benchmarks/study01
```

## V40 prototype · Archive

![Fully correct answers and working set](comparison.svg)

| Model | Setup | Full /32 | Numerical /20 | General /12 | Mean, s | RAM, MiB |
|---|---|---:|---:|---:|---:|---:|
| Qwen3.5 4B | Alone | 19 | 9 | 10 | 8.79 | 2725 |
| Qwen3.5 4B | V39 | 23 | 13 | 10 | 9.46 | 2725 |
| Qwen3.5 4B | V40 | 26 | 16 | 10 | 9.65 | 2725 |
| Qwen3 8B | Alone | 19 | 10 | 9 | 20.51 | 4619 |
| Qwen3 8B | V39 | 24 | 15 | 9 | 22.21 | 4619 |
| Qwen3 8B | V40 | 24 | 15 | 9 | 21.43 | 4619 |

### Study design

Each model ran in three modes. The standalone writer received the question. V39 added a specialist result. V40 also checked the choice of operation. Eight groups contained four tasks each, covering arithmetic and Python, word problems, lists, composite operations, boundary cases, logic, reading and everyday explanations.

The 32 requests formed 16 English–Russian pairs. One evaluator scored replies with configuration names hidden. Identical inputs to the same model reused the same reply. There was no training on test questions. The reply limit was 96 tokens.

Moving from V39 to V40 fixed five answers and lost two for 4B. For 8B it fixed two and lost two. Both models sometimes lost useful records about duplicates. Against standalone 8B, 4B + V40 recorded eight wins, one loss and 23 ties. The two-sided paired test gave p = 0.0625. The sample was small and heavily weighted toward calculation.

### Measurement boundaries

CPU was capped at 50% with the GPU disabled. Mean generation time includes planner generation when called. Loading, unloading, routing and verification are excluded. Initial startup took 6.31 s for 4B and 7.34 s for 8B.

Memory is the largest working set sampled after generation. Short peaks could be missed. Adding modules barely changed memory use for a given writer. Savings depend on being able to choose a smaller writer for a specific task.
