[Русский](../../ROADMAP.md) · **English** · [Deutsch](../de/roadmap.md) · [简体中文](../zh-CN/roadmap.md)

[Overview](README.md)  ·  **Roadmap**  ·  [Architecture](architecture.md)  ·  [Modules](modules.md)  ·  [Benchmarks](benchmarks.md)  ·  [Contributing](contributing.md)

# Roadmap

**Status after 0.4.0.** Work on routing between language models is on hold. The notes below preserve completed work and earlier hypotheses. There is no release schedule for these research directions.

Which tasks can a small local model with specialists handle in place of a larger model on the same computer? The primary measures are **final answer quality**, end-to-end latency and peak memory.

## Implemented and checked

| Component | What you can verify today |
|---|---|
| Core and bus | Attach or remove functions without changing the core. Check source identity, conflicts and packet size. |
| Memory | Scoped read and write access, caching, RAM or SQLite storage. Vector consumers must declare a compatible space. |
| Orchestration | Rules select a calculation. An optional planner can propose an operation that the host checks against the question. Switch writers by alias. |
| Resources | One active server per interpreter. Local GGUF inference was exercised on CPU under Windows resource limits. |
| Extensions | A brightness measurement and a single-finger simulation can run together. Removing either leaves the other available. |

[Issue #1](https://github.com/Anatomik5/modular-core/issues/1) fixed sums that explicitly retain duplicates. Correct decisions and appropriate abstentions rose from 75 to 135 across 135 logic checks. [Issue #2](https://github.com/Anatomik5/modular-core/issues/2) stopped an idle calculator from crowding out other data. Mismatches fell from 11 to 0 across 21 configuration pairs. These checks cover the specific fixes.

## Specialist coverage

Use `--specialists` for conversions, percentages and clock intervals. In [trial 02](benchmarks.md) the new providers changed writer input on only 2 of 12 targeted requests. Both writers already answered those correctly. Total scores on 30 fresh requests matched the prior configuration.

**Trial 03.** In `GuidedPipeline`, routing, argument extraction and numeric verification are separate. On the same 18 new target questions, the previous setup delivered 0 calculations and the new one delivered 12. The three specialists did not activate on the 14 transfer and control cases.

**Trial 04.** Two small neural advisors were tested. Rejecting unreliable hypotheses remains an open problem. On a fresh set compare independent drafting followed by checking with direct exposure to advice. Count spoiled answers and include the full cost of another pass.

**Trial 05.** A single writer is selected with eligibility measured on separate tasks.

## When to reopen the experiment

First test one new coding specialist on 100 fresh tasks with executable checks. The proposed threshold is a gain of at least 10 percentage points over 8B with paired p < 0.05 and no more than 5% truncated replies. Stop before changing the core if the candidate fails.

If it passes, freeze four configurations for 400 different questions, half outside coding. Compare 8B alone, the specialist alone, routed 8B and 14B. Continue only with a gain of at least 5 points over 8B at paired p < 0.05, a loss of at most one point outside coding, a score at least as high as 14B, at least 15% less peak RAM than 14B and no higher end-to-end p95 latency including switches. These are proposed criteria for a future test.

## Earlier research plan

| Stage | Work | Acceptance criteria |
|---|---|---|
| 01 · Complete | [Four configurations on 24 tasks](benchmarks.md). | 96 replies graded. The screen supports a larger replication. No gain on general tasks. |
| 02 · Select before calling | Describe each module’s capabilities and cost. Compare preselection with calling all registered functions. | Fewer unnecessary calls, no increase in missed sources and no drop in full-credit answers on held-out requests. |
| 03 · Test reliance on evidence | Change one observation at a time while keeping the question fixed. Compare valid, missing and contradictory records. | Report correct changes in answers, errors induced by false records and regressions on general questions separately. |
| 04 · Portable memory | Track source, expiry and revision. Change the writer, restart the host and revoke access to a subset of records. | The next model receives current, permitted facts. Expired, revoked and out-of-scope records stay out of context. |
| 05 · Configurable builds | Assemble an independent backend and a new domain module from a configuration file. | Two distinct builds run without core edits or retraining. The remaining components still work when a source is removed. |

## Decision rule

Set the acceptable quality loss and resource budget before each trial. Keep the simpler configuration for tasks where the smaller stack misses either target. Use separate training, calibration and final evaluation data. The [prototype results](benchmarks.md) are a historical reference.
