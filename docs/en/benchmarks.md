[Русский](../../benchmarks/README.md) · **English**

[Overview](README.md)  ·  [Roadmap](roadmap.md)  ·  [Architecture](architecture.md)  ·  **Benchmarks**  ·  [Contributing](contributing.md)

# Trial 07 · Does checking long answers help?

[Protocol](../../benchmarks/study07/protocol.md) · [Tasks and checks](../../benchmarks/study07/long_final.json) · [All replies](../../benchmarks/study07/long_final.jsonl)

40 hidden tasks: 20 functions and 20 texts with requirements. Only a fully correct answer counts.

| Method | Correct of 40 | Functions | Texts | Against the draft |
|---|---:|---:|---:|---|
| 4B draft | 13 | 4 | 9 | — |
| Review by Gemma | 11 | 3 | 8 | +1 −3, p = 0.63 |
| Review by the 4B itself | 14 | 4 | 10 | +3 −2, p = 1 |
| Test run | 13 | 4 | 9 | +0 −0 |

**No check helped**, so by the protocol all of them stay off by default.

**Running the examples finds errors reliably, but the 4B model does not repair them.** It rejected 10 functions and all 10 were indeed wrong. Of the five that passed the examples, four were correct. The other five could not be checked. Repair with thinking hit its limit all 10 times and was removed. When enabled, the check now says that the program fails the examples.

**The kind of question was often wrong:** 35 of 100 correct. 19 of 20 requests to write a function went to the council for short answers. After the trial, sorting became a simple choice between a short and a long answer. It is right in 51 of 51 cases, but 23 of those were used for tuning.

**What is missing.** The short questions were stopped after 31 replies at the owner's decision, before any score was read. Whether a separate order of attempts per kind pays off remains unknown.

## Which model should write programs

A quick check on the 20 functions of trial 07. They are open by now, so it helps to choose a model but proves no quality. Repeat the count with `python -m benchmarks.coding report four seed`.

| Writer | Correct of 20 | With repair by examples |
|---|---:|---:|
| **Seed-Coder 8B** | **9** | 9–10 |
| Qwen3.5 9B | 7 | 7 |
| Qwen3.5 4B | 4 | 4 |
| Qwen2.5-Coder 7B | 3 | 3 |

- Seed-Coder beat the 4B model on 6 tasks and lost one, p = 0.13. The advantage is likely but not proven.
- Repair hardly helps: it added one function of 20, and only when Seed-Coder copied the examples itself.
- The 4B model prepares the examples to run. All 5 functions rejected this way were wrong. Seed-Coder in that role rejected two correct ones. Passing guarantees nothing: 7 of the 10 that passed were correct.

---

# Trial 06 · Can 4B models together match a 14B model?

[Protocol](../../benchmarks/study06/protocol.md) · [Questions and key](../../benchmarks/study06/final.json) · [All replies](../../benchmarks/study06/final/)

| System | Correct of 60 | Correct when agreed |
|---|---:|---:|
| **Council: 4B both ways + thinking + Gemma** | **53** | 47/48 |
| 4B both ways + thinking | 52 | 41/42 |
| **14B both ways** | **49** | 23/24 |
| 4B both ways + Gemma | 47 | 43/45 |
| 4B reasoning | 45 | — |
| 14B program | 44 | — |
| 4B both ways | 42 | 27/27 |
| 4B program | 34 | — |
| 14B reasoning | 32 | — |

**Primary comparison.** The council won 8 questions and lost 4, p = 0.39. Under the protocol the only conclusion is that no difference was detected. This proves neither an advantage nor equality.

**What helped.** Thinking on disputed questions fixed 11 answers and broke one (p = 0.006). Gemma added one more question after it. Against the 14B model without tools, the council won 22 questions and lost one (p < 0.001).

**What it cost.** 4145 tokens per question on average, against 661 for 14B. At the speeds measured on this server (5.4 and 2.4 tokens per second) that is about 13 minutes against 5. This is computed from tokens and excludes loading models and reading the question.

**Limits.**

- Qwen3.5 4B is newer than Qwen3 14B. By reasoning alone the 4B model solved 45 questions and the 14B model 32, so part of the gain comes from the model generation and not from the council.
- The 14B model was not given thinking mode. The optional extra run named in the protocol was not done, and with it the 14B model might have scored higher.
- 15 of 33 thinking attempts gave no answer, all because they hit the length cap.
- Every question has a short answer. Writing and conversation were not tested.
- The run was interrupted by a time limit several times and resumed from finished answers.

```sh
python -m benchmarks.council_report final
```

> **Archive.** Trials 01–05 tested the previous design. Its code and recount commands, except `inspect05`, remain in [version 0.4.0](https://github.com/Anatomik5/modular-core/tree/c0b4efee1c22b95e9b8e1f338d4d1cffdbd2c6d7). Data and protocols are kept here.

# Trial 05 · Can an 8B with specialists beat 14B?

[Protocol](../../benchmarks/study05/protocol.md) · [Qualification](../../benchmarks/study05/qualification/summary.json) · [Profile](../../benchmarks/study05/profile.json) · [Questions](../../benchmarks/study05/final/questions.json) · [References](../../benchmarks/study05/final/rubrics.json) · [Reviews](../../benchmarks/study05/final/reviews.json) · [Summary](../../benchmarks/study05/final/summary.json)

![One writer per question · 32 new tasks](qualified.svg)

| Setup | Correct | Code /8 | Math /8 | General /8 | Logic /8 | Peak, MiB |
|---|---:|---:|---:|---:|---:|---:|
| 8B alone | 18/32 | 6 | 5 | 5 | 2 | 4656.1 |
| 8B with admission | 18/32 | 6 | 5 | 5 | 2 | 4656.1 |
| Ungated | 14/32 | 4 | 3 | 5 | 2 | 4656.1 |
| 14B alone | 19/32 | 5 | 4 | 7 | 3 | 5624.8 |

On 32 new questions **qualified 8B scored 18/32 and standalone 14B scored 19/32**. Neither specialist qualified, so 8B wrote every answer. Ungated dispatch scored 14/32. The library contains nominally 8B + 7B + 7B, with one active writer per request.

**Admission.** On separate questions Qwen2.5 Coder 7B scored 4/8 versus 2/8 for Qwen3 8B. Admission required at least five correct, a net gain of two and at most one lost base success. Qwen2.5 Math 7B scored 0/8 versus 3/8. Both sets and thresholds were frozen beforehand. The weight-pinned profile was sealed before final inference. No training.

**Attribution.** Ungated specialists wrote 12 answers, fixing f05 and spoiling f01, f02, f06, f09 and f11. Routing identified all eight code tasks and three out of eight math tasks, with reasoning case f29 misrouted to Math. On all final in-domain questions Coder scored 4/8 versus 6/8 for 8B. Math scored 0/8 versus 5/8. All 17 Math calls across both sets exhausted the 96-token budget. This tests short complete answers. Longer mathematical generation remains untested.

**Comparison.** Against Qwen3 14B the qualified system recorded 5 wins, 6 losses and 21 ties (two-sided exact sign test p = 1). This establishes neither superiority nor equivalence. The 14B used more aggressive UD-IQ3_XXS compression, the others Q4_K_M. Peak working set with weights was 17% lower. Warm medians exclude loading and switching. Identical model inputs were reused. Two masked reviews agreed on 32/32 qualification texts and 81/81 final texts. Each final group contains four Russian and four English questions. Replay requires `psutil`.

```sh
python -m benchmarks.selection_report qualification report benchmarks/study05/qualification
python -m benchmarks.selection_report final report benchmarks/study05/final
```

---

### What the logs can establish

The recount uses 81 recorded answers to 32 questions, including five extra diagnostic calls. Identical requests to one model shared a generation across configurations. Picking the highest graded available reply from 8B, Coder or Math yields 19/32 in hindsight. A deployed router does not know the grades.

The unscreened route would require 16 model changes in the recorded question order. End-to-end latency for that session was never measured. The logs retain peak RSS and sample counts without the full time series. The 96-token limit for Math, different quantization, 32 internal questions and manual grading constrain the conclusions. For example, on f32 flipping the seven-minute glass at minute four also works. The rubric lists only the four-minute glass. Original grades are unchanged.

Replace `f05` with any ID through `f32` to inspect a single case. These commands use the standard library and do not run a model.

```sh
python -m benchmarks.inspect05
python -m benchmarks.inspect05 f05
```

# Trial 04 · Do small neural advisors help?

[Protocol](../../benchmarks/study04/protocol.md) · [Questions](../../benchmarks/study04/questions.json) · [References](../../benchmarks/study04/rubrics.json) · [Reviews](../../benchmarks/study04/reviews.json) · [Summary](../../benchmarks/study04/summary.json) · [Switching](../../benchmarks/study04/interactive.json)

![Results on 48 fresh questions](neural.svg)

| Setup | Correct | RU /24 | EN /24 | Median, s | Peak, MiB |
|---|---:|---:|---:|---:|---:|
| 4B alone | 23/48 | 10 | 13 | 8.105 | 2749.2 |
| 4B with tools | 23/48 | 10 | 13 | 8.107 | 2749.2 |
| 4B with advice | 19/48 | 9 | 10 | 11.261 | 2749.2 |
| 8B alone | 25/48 | 14 | 11 | 18.386 | 4660.5 |

**The primary criterion was missed.** Against plain Qwen3 8B, Qwen3.5 4B with advice won 6, lost 12 and tied 30 (two-sided exact sign test p = 0.238). Peak memory fell by 41% but quality did not improve. Eight new questions each on logic, code, knowledge, language, planning and math, balanced between Russian and English within each group. The previous tools produced no records on this set, leaving the guided and plain 4B inputs identical.

**Contribution.** Qwen2.5 Instruct 1.5B delivered 20 of 28 consultations with no wins and four losses (n06, n23, n26, n42). Qwen2.5 Coder Instruct 1.5B delivered six of eight. The character index improved on n13, but the writer adopted an incorrect dictionary size on n15. Overall, one win, five losses and 42 ties against guided 4B (p = 0.219). Equal grades can hide wording changes. Incorrect advice passed format checks. The feature remains experimental.

**Evaluation.** 158 calls excluding cold starts. Identical inputs within one question and model were reused. Masked reviews agreed on 120 of 122 texts. Before decoding, n25b and n39b received credit for the correct sentence and complete order in prose. Rejecting both subtracts one point from each arm. Wording sometimes hinted at consultation. No training or outcome tuning.

**Cost.** Warm batch medians include consultation and verification. Across 48 questions, 4B with advice took 537 s versus 403 s for the previous profile. The three 4B profiles share a peak measurement. The comparison includes sequential specialist runs and mapped weights. On one separate interactive example a cold switch took 12.28 s and the repeat with cached advice and a warm 4B took 6.13 s. Replay requires `psutil`.

```sh
python -m benchmarks.neural_report report benchmarks/study04
```

---

# Trial 03 · Can a modular 4B beat an unaided 8B?

[Protocol](../../benchmarks/study03/protocol.md) · [Questions](../../benchmarks/study03/questions.json) · [References](../../benchmarks/study03/rubrics.json) · [Controls](../../benchmarks/study03/control.jsonl) · [Guided](../../benchmarks/study03/guided.jsonl) · [Reviews](../../benchmarks/study03/reviews.json) · [Summary](../../benchmarks/study03/summary.json)

![Effect of modules on accuracy](guided.svg)

| Setup | Correct /32 | Target /18 | Other /14 | RU /16 | EN /16 | Median, s |
|---|---:|---:|---:|---:|---:|---:|
| 4B alone | 19 | 13 | 6 | 11 | 8 | 8.19 |
| 4B previous | 23 | 13 | 10 | 13 | 10 | 8.19 |
| 4B before check | 24 | 14 | 10 | 13 | 11 | 8.82 |
| 4B after check | 25 | 15 | 10 | 13 | 12 | 8.82 |
| 8B alone | 18 | 11 | 7 | 10 | 8 | 17.64 |
| 8B previous | 20 | 11 | 9 | 11 | 9 | 17.65 |
| 8B before check | 25 | 16 | 9 | 13 | 12 | 17.69 |
| 8B after check | 25 | 16 | 9 | 13 | 12 | 17.69 |

**Primary comparison.** Guided 4B beat plain 8B on 9 questions, lost on 2 and tied on 21. The two-sided exact sign test yielded p = 0.0654 against a 0.05 threshold. This is a sample win. Calculations are deliberately overrepresented with 18 of 32 questions. The remaining 14 cover six tricky conditions, four existing skills and four general questions. Every configuration scored 2/4 on general questions.

**Attribution.** The previous stack added 4 correct answers to Qwen3.5 4B and 2 to Qwen3 8B. Routing and extraction together added 1 and 5 more. Target coverage rose from 0 to 12 of 18. All 12 calculations were correct. None of the three specialists fired on the other 14 cases. Verification changed one 4B answer in h14, fixing 245 minutes to 265. No 8B output was replaced. In h16 the 4B verifier accepted 389 but the explanation was wrong, so the answer scored zero.

**Method.** Data and criteria were locked before controls and the extension before guided inference. No training or outcome tuning. Two masked reviews agreed on 96/96 texts. Reusing identical inputs within each question and writer yielded 256 scores from 96 calls including intermediate profiles. Median timings include preparation, generation and applicable checks, with shared measurements. Peak working sets including weights were 2750.0 and 4658.7 MiB. CPU only, capped at 50%, one model at a time. Replay requires `psutil`.

```sh
python -m benchmarks.guidance_report report benchmarks/study03
```

---

# Trial 02 · Adding specialists

[Protocol](../../benchmarks/study02/protocol.md) · [Tasks](../../benchmarks/study02/questions.json) · [Rubrics](../../benchmarks/study02/rubrics.json) · [Replies](../../benchmarks/study02/generations.jsonl) · [All comparisons](../../benchmarks/study02/summary.json) · [Probe design](../../benchmarks/study02/direct/protocol.md) · [Probe results](../../benchmarks/study02/direct/summary.json)

![Trial 02 · Adding specialists](scale.svg)

| Setup | Full /30 | Targeted /12 | RU /15 | EN /15 | Median, s | p95, s |
|---|---:|---:|---:|---:|---:|---:|
| 4B alone | 14 | 7 | 5 | 9 | 6.94 | 10.28 |
| 4B prior | 15 | 7 | 5 | 10 | 6.95 | 11.51 |
| 4B full | 15 | 7 | 5 | 10 | 7.12 | 11.51 |
| 8B alone | 18 | 8 | 8 | 10 | 17.51 | 29.31 |
| 8B prior | 20 | 8 | 9 | 11 | 17.52 | 29.31 |
| 8B full | 20 | 8 | 9 | 11 | 17.73 | 29.31 |

**Main set.** Thirty fresh questions split evenly between English and Russian. Four per new specialty and six each for harder conditions, legacy skills and general tasks. Qwen3.5 4B and Qwen3 8B received the same raw data. The prior modules fixed one answer for 4B and two for 8B, all from signal processing.

The new specialists changed only two conversion inputs. Both writers already answered them correctly. Each writer recorded zero wins, zero losses and 30 ties against its prior configuration. The improvement criterion failed. The full profiles solved 1 and 3 of six harder cases and 6 and 4 of six general cases respectively.

### Separate probe using supported wording

| Writer | Alone | Prior | + units | + percentages | + intervals |
|---|---:|---:|---:|---:|---:|
| 4B | 9/12 | 9/12 | 9/12 | 10/12 | 10/12 |
| 8B | 8/12 | 8/12 | 9/12 | 10/12 | 12/12 |

After observing low coverage we registered 12 new tasks in supported formats. Code and weights remained fixed. Each column adds a module to the preceding profile. All 12 records were correct. For 4B, one percentage answer improved. For 8B, one conversion, one percentage and two intervals improved. No scores fell. On d11, 4B dismissed the correct 273 minutes. On d12 it reversed the interval endpoints in its explanation. The two sets measure different conditions. Their scores must stay separate.

### Measurement

Five profiles per writer yielded 300 combinations in the main set and 120 in the probe. Identical inputs for the same question and writer shared a reply. Excluding startup, there were 68 and 48 actual generations. Two masked reviews agreed on 67/68 and 48/48 replies. The disagreement was settled before decoding. No training or tuning on results.

Time estimates combine measured preparation and the corresponding generation including local transport. Main study peak working sets were 2749.8 and 4657.4 MiB across profiles for each writer. Cold requests took 5.41–5.48 and 10.19–13.22 s respectively. CPU capped at 50%, GPU disabled. Recompute with `psutil` installed.

```sh
python -m benchmarks.scale_report report benchmarks/study02
python -m benchmarks.direct report benchmarks/study02/direct
```

---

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
