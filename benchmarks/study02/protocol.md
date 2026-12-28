# Trial 02 · Incremental effects of three specialists

Base implementation cb2de86. Lock all inputs before the first call. No training, calibration, prompt tuning, model selection, retries of failed answers or changes after seeing test results. No use of trial 01 scores as a control. The questions are new and internal, written separately from the specialist implementation. The author knows the domains. The programmer has no access to the questions during development. The cases become regression tests after disclosure.

## Design

Two local writers (Qwen3.5 4B and Qwen3 8B Q4_K_M), each with five profiles. The four main configurations use the empty and full profiles for each writer. The other three profiles per writer identify incremental changes.

| Profile | Registered capabilities |
|---|---|
| plain | Empty hub and direct question |
| prior | Original tools plus trial 01 signal providers for matching raw measurements |
| units | Prior plus unit conversions |
| percentages | Previous row plus percentage operations |
| full | Previous row plus clock intervals |

Only the question enters the application. Every configuration has the same raw inputs. No question id, family or answer key is passed to the writer or specialist. No neural planner. Both writers receive the same system instructions. Generation uses seed 36, temperature zero, 96 output tokens, a 512-token context, disabled prompt cache, one CPU-only server, 50% CPU and a 512 MiB Windows Job commit limit plus mapped weights. psutil is needed only by the benchmark.

Thirty new one-line questions, equally split between English and Russian within each group. Four per new specialty, six harder requests in related domains, six legacy tasks and six general tasks. This deliberately favors the new capabilities and cannot estimate natural chat frequency. It includes only two joint signal questions.

## Measurements

- Shuffle with seed 92476. Use four sequential sessions, 8B, 4B, 4B, 8B, processing matching halves in both sizes. Each begins with an unscored cold request through the server. No OS cache flush.
- For each question and writer generate once per distinct final prompt including guidance. Identical inputs under the same model and settings reuse the exact same response. Rotate preparation order and reverse distinct prompt order on alternating cases. Save mappings, dropped records, timing and text. Report logical comparisons and actual calls separately.
- Estimate latency by adding measured per-profile preparation (including sensor setup) to measured generation and local transport for that prompt. Report median and nearest-rank p95. These are paired estimates, not independent timing samples. Track the highest sampled working set of the host and child processes with a 50 ms polling pause, and the Windows server peak separately. Shared pages may count twice. Memory is shared across profiles in one session.
- Stop on infrastructure failure and retain incomplete output. Do not substitute another model. Only complete matched sessions enter the comparison.

## Blind grading and decision

Grade distinct replies within each question under randomized identifiers. Two independent masked reviews use the written rubric. Give one point only for a correct result with all requested parts and no materially false explanation. Ignore cosmetic formatting and length. Truncated replies count only when already complete and consistent. Resolve disagreements before decoding. Exact duplicates share a score.

Primary comparison for each writer is full versus prior on all 30 cases. Report paired wins, losses, ties and a two-sided exact sign test excluding ties. Also show the two-test Bonferroni adjustment. Do not pool writers as independent samples. A positive exploratory signal requires a strictly higher total and a strictly higher score on the 12 targeted tasks, with zero lost answers on the six legacy and six general tasks. Report hard-case losses separately. Check coverage, regressions and language breakdown. Other contrasts and successive differences are descriptive. A positive result supports testing on a larger independent sample. It does not imply a linear scaling law, general superiority or equivalence.
