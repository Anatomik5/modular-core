# Trial 05 · Qualify specialists before dispatch

Can an 8B host and two 7B specialists outperform one 14B under a smaller peak resident memory budget? This is an internal, bilingual test of short complete answers. Nominal parameters in the library are not simultaneous compute. There is no training, weight fusion, prompt rewriting or hidden-state transfer. One writer receives the original question, with no hints, grades or domain labels.

## Locked roles

- Base: Qwen3 8B Q4_K_M. Code: Qwen2.5 Coder 7B Instruct Q4_K_M. Math: Qwen2.5 Math 7B Instruct Q4_K_M.
- Reference: Qwen3 14B UD-IQ3_XXS. Its more aggressive compression is a material limitation. Only this file is compared. A 4-bit 14B would exceed the local memory budget.
- One local CPU server at a time, 50% CPU, Windows Job commit ceiling 512 MiB plus mapped weights, no GPU. Admit candidates at a peak of at most 7500 MiB. Verify SHA-256 before inference. If available RAM is insufficient, wait or defer that alias. Keep incomplete benchmarks explicitly incomplete.
- Same server settings as trial 04. Use the standard system instruction, maximum 96 generated tokens per question, fixed seed 36 and temperature zero, context 512, no prompt cache or reasoning mode. One unscored startup request per alias and phase. Save each output immediately. Do not retry scored questions or drop hard cases.

## Separation

An independent author composes both sets without seeing the new implementation. The implementer sees neither set. Freeze both and the grading protocol before qualification. Freeze all routing code before opening the qualification answers. No final inference or scoring until admission decisions are sealed. Calibration uses 16 questions (8 code, 8 math). Compare each specialist directly to the base in its own domain. Count all questions in that domain, whether or not they would route. Admit only if at least 5/8 are correct, the net gain is at least 2 and at most one base success is lost. Higher count wins, then fewer losses, lower observed peak, then alias. These are design thresholds for a pilot, not proof of expertise. No re-selection on final results.

Final evaluation uses 32 other questions, eight each for code, math, general and reasoning. Each group is equally split between Russian and English. Shuffle with seeds 5051 and 5052 for calibration and final respectively. Four arms:

1. Standalone 8B.
2. Ungated dispatch to a 7B whenever the fixed router recognizes exactly one specialty, otherwise 8B.
3. Qualified dispatch with the same router and 8B fallback.
4. Standalone 14B.

Identical model and question pairs share a generation. Run both specialists on their entire final domain as an extra diagnostic of missed routes, even if rejected. This diagnostic uses labels only for measurement and cannot affect dispatch or profile selection. Compare final texts on all questions. Measure the specialist cost only if selected. Report warm median generation plus routing time and peak process-tree RSS including mapped weights and host. Use the maximum across sessions of the selected models, not their sum. Sequential sessions share measurements. Batched timing excludes startup, switching and one-time file validation. It cannot establish interactive speed.

## Grading and decision

Mask and randomize distinct answers within each question and collect two independent binary reviews. Require the correct result and all requested parts, with no materially false explanation. No explanation needed unless the question asks. Ignore style unless explicitly requested. Truncation is acceptable only if the answer is already complete. Resolve disagreements and freeze grades before unmasking each phase. No changes after seeing final grades.

Primary outcome: qualified versus 14B. A sample win requires more fully correct answers and a smaller peak working set. Report paired wins, losses, ties and an exact two-sided sign test excluding ties, with a .05 threshold. Also require positive incremental accuracy against 8B before attributing any benefit to specialists. All other contrasts are descriptive. No extrapolation to other quantizations, longer conversations or other domains.
