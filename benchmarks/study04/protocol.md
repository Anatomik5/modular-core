# Trial 04 · Does neural advice help under a smaller resident memory budget?

Base dc6a7de. Four matched arms on 48 fresh questions. Qwen3.5 4B plain, the previous 4B GuidedPipeline, the same 4B with a selected local neural specialist in addition to the guided tools, and Qwen3 8B Q4_K_M plain. Neural roles use separate Qwen2.5 Instruct 1.5B and Qwen2.5 Coder Instruct 1.5B weights. A budget of one specialist per question is the default. Candidates are hypotheses in text, not access to another model's hidden states. No online service, fitting, retrieval of references, or training.

## Predefined decisions

The primary question is whether the ensemble scores higher than plain 8B on **all 48** while its peak sampled working set is lower. Report paired wins, losses and ties. A sample win requires both conditions. To claim a reliable quality advantage require an exact two-sided sign test below .05 excluding ties. The critical attribution check is ensemble versus guided 4B, with identical writer settings and tools. An advantage over 8B alone cannot establish a neural contribution. The other comparisons and any subsets are descriptive. Do not pick an arm based on the scores or pool old tests into the new sample.

There are eight questions each on logic, code, knowledge, language, planning and math. Four Russian and four English per group. Independent authorship, no access by the implementer. This is a deliberately balanced internal suite, not an estimate for everyday traffic. Freeze prompts, references, protocol, code and binary hashes before the evaluated runs. After disclosure these questions become regression cases. No tuning on them, no answer retries and no post-hoc exclusions.

## Procedure

Shuffle once with seed 40517. Only the question enters the application. Plan using a fresh application per question without subject labels or past test answers. Run specialists by alias, close each before the next, then run all 4B profiles together. Run the 8B reference first if memory allows after file validation, otherwise last. One local model at a time. Reuse a generation only for byte-identical writer inputs on the same question and weights. Vary profile order deterministically. Preserve every expert output, including rejected and truncated proposals. Missing or rejected advice falls back to the guided request. Never retry a scored response. In case of interruption, preserve the log and resume only unrecorded calls. If the 8B run cannot fit, mark that comparison unavailable.

Same local server, 512 context, temperature zero, seed 36, prompt caching disabled, max 96 writer tokens. Same system prompt across writers. Expert calls use their own short instructions with at most 48 generated tokens. One unscored cold request per alias. CPU cap 50% and Windows Job commit limit 512 MiB plus mapped weights. No GPU. Refuse to start an alias without enough free memory. Measure process-tree resident peak including mapped pages and sampling host at about 50 ms intervals. Compare the maximum across both specialist sessions and the shared 4B session with the 8B session. Shared DLL pages can be counted twice. This does not measure disk, system-wide cache or VRAM.

Report warm batch time per response including planning, each attempted specialist, preparation, writer generation and verification. Identical generations share timing. Include cold starts separately. Batching amortizes loading. Time a separate single interactive call with model switching on a development prompt outside the holdout, if possible. No inference about interactive latency from batch figures alone.

## Scoring

Randomly mask distinct final texts per question. Independently grade them twice with the question and reference, no model or profile labels. Score 1 only for the complete requested result with no materially false reasoning. Brief results alone suffice if no explanation was requested. Ignore style unless requested. A truncated response counts only if complete. Settle disagreements and commit assessments before decoding. Report agreement and every changed outcome, including losses. No grading based on the presence of a module or the model's claimed confidence.
