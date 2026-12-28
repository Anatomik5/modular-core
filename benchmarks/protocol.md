# Trial 01 · Matched local inference

Frozen before generation. Base code 20014a8, Python 3.12, Windows, psutil 7.1.0. No training, tuning, calibration or answer retries. This is a small internal evaluation. The test author received the task outline and project context. The questions were written separately from the implementation. The resulting set is for regression testing after disclosure.

## Conditions

- Two writers, Qwen3.5 4B and Qwen3 8B Q4_K_M, each alone and with modules. Use pinned hashes in freeze.json. CPU 50% and 512 MiB committed memory for the launcher and server, file-backed weights extra. GPU off.
- Same full question in all four conditions. Same writer instructions, temperature zero, seed 36, 96 output tokens, 512 context, prompt cache disabled. Each condition generates independently. Compare the built-in deterministic pipeline, without a neural planner, against direct generation. Avoid mixing in the cost of a third model.
- Use all 24 short questions, six each for direct calculations, boundary conditions, general tasks and joint signals. Each group has three Russian and three English requests. The same raw pixels, force and task definition appear in both conditions. For matching syntax the modular arm adds observations from the sample grayscale and single-finger functions. Intensity equals force by definition. Neutral surface, unit duration, fresh state. No rubric or group label enters a model.
- Shuffle once with seed 80621. Four sequential sessions in 8B, 4B, 4B, 8B order. Each processes half the set, alternating plain and modular order within pairs and reversing order across writers. Each session starts with a separate unscored cold request. Each combination has one cold observation. This is a fresh process, with no OS cache flush. Stop on infrastructure failure and keep the partial log.

## Primary outcome and decision

A complete answer must meet the prewritten rubric, answer every requested part and contain no materially false explanation. Use binary scores. Minor wording, formatting and brevity differences are acceptable. A truncated answer qualifies only if already complete. Report all failures. Judge unique replies per question under randomized identifiers with model, panel, timing and supplied context hidden. Exact duplicates share a grade. Separate review resolves disagreements before decoding. No changes to the test or model after seeing results.

Compare full answers and paired wins, losses and ties for both module effects, plain and modular size differences, and 4B with modules against 8B alone. Report all four categories and an exact two-sided paired sign test for the primary comparison (4B with modules vs 8B alone). A result is a candidate for a larger replication only if 4B with modules scores at least as many full answers as 8B alone overall and on general questions, uses at least 25% less observed peak RAM and has no higher median latency. This exploratory rule does not establish equivalence.

## Measurement

Time from pipeline construction and sensor preparation to return of final text, including routing, local transport and generation. Report median and nearest-rank p95 for 24 warm requests per configuration. Cold timing includes server launch through the first unscored response. Disk hashing and process teardown excluded.

Sample the host, launcher and server working sets about every 50 ms. Report the highest observed sum across both sessions per writer and the server's own Windows peak working set separately. Shared pages can be counted more than once. Short spikes can be missed. Plain and modular requests alternate in the same process, so the memory peak belongs to the writer pair. Do not attribute a difference between these modes.

## Reproduction

Use the runtime configuration from the project with aliases named `four` and `eight`. Install psutil for measurement only. From the repository root run `python -m benchmarks.trial models.local.toml target/trial01` with a new output directory. The benchmark verifies the questions, scoring key, protocol, runner, model files and server before launching. The model files and executable remain local.
