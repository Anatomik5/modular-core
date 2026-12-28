[Русский](../../benchmarks/README.md) · **English** · [Deutsch](../de/benchmarks.md) · [简体中文](../zh-CN/benchmarks.md)

[Overview](README.md)  ·  [Roadmap](roadmap.md)  ·  [Architecture](architecture.md)  ·  [Modules](modules.md)  ·  **Benchmarks**  ·  [Contributing](contributing.md)

# Short-task benchmarks

**Historical V40 study.** The standalone library changed context assembly and source labels. It has yet to be evaluated on a fresh blind sample.

![Fully correct answers and working set](comparison.svg)

| Model | Setup | Full /32 | Numerical /20 | General /12 | Mean, s | RAM, MiB |
|---|---|---:|---:|---:|---:|---:|
| Qwen3.5 4B | Alone | 19 | 9 | 10 | 8.79 | 2725 |
| Qwen3.5 4B | V39 | 23 | 13 | 10 | 9.46 | 2725 |
| Qwen3.5 4B | V40 | 26 | 16 | 10 | 9.65 | 2725 |
| Qwen3 8B | Alone | 19 | 10 | 9 | 20.51 | 4619 |
| Qwen3 8B | V39 | 24 | 15 | 9 | 22.21 | 4619 |
| Qwen3 8B | V40 | 24 | 15 | 9 | 21.43 | 4619 |

## Study design

Each model ran in three modes. The standalone writer received the question. V39 added a specialist result. V40 also checked the choice of operation. Eight groups contained four tasks each, covering arithmetic and Python, word problems, lists, composite operations, boundary cases, logic, reading and everyday explanations.

The 32 requests formed 16 English–Russian pairs. One evaluator scored replies with configuration names hidden. Identical inputs to the same model reused the same reply. There was no training on test questions. The reply limit was 96 tokens.

Moving from V39 to V40 fixed five answers and lost two for 4B. For 8B it fixed two and lost two. Both models sometimes lost useful records about duplicates. Against standalone 8B, 4B + V40 recorded eight wins, one loss and 23 ties. The two-sided paired test gave p = 0.0625. The sample was small and heavily weighted toward calculation.

## Measurement boundaries

CPU was capped at 50% with the GPU disabled. Mean generation time includes planner generation when called. Loading, unloading, routing and verification are excluded. Initial startup took 6.31 s for 4B and 7.34 s for 8B.

Memory is the largest working set sampled after generation. Short peaks could be missed. Adding modules barely changed memory use for a given writer. Savings depend on being able to choose a smaller writer for a specific task. The [next comparison](roadmap.md) will cover the full request lifecycle.
