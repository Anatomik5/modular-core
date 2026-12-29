# Trial 06 · Can a council of 4B models match a 14B model given the same tools?

Fixed before any inference on `final.json`. The questions were written by an independent author who did not see the implementation. The implementer has not read them. `dev.json` was used for tuning, and `dev_v1` keeps the pass made before the program prompt was revised.

## Members

All files are Q4_K_M from Docker Hub `ai/`, checked by SHA-256.

- Council: Qwen3.5 4B `00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4` and Gemma 3 4B `04a43a22e8d2003deda5acc262f68ec1005fa76c735a9962a8c77042a74a7d19`.
- Reference: Qwen3 14B `5eaa0870bd81ed3b58a630a271234cfa604e43ffb3a19cd68e54a80dd9d52a66`.

Methods, identical for every model: `reason` (up to 2048 tokens) and `code` (up to 1536 tokens, the program is executed locally). `think` is the model's own thinking mode, up to 6144 tokens. Temperature 0, seed 36. A truncated reply does not vote. Engine: llama.cpp vendored in llama-cpp-python 0.3.38, CPU only, 4 threads.

## Systems

- **Primary: `4B both + think + Gemma`.** Stage 1: 4B program and 4B reasoning. Stage 2, only without agreement: 4B thinking. Stage 3, only if still without agreement: Gemma program and reasoning. Two equal answers end the search. A tie goes to the earliest attempt, the program first.
- **Primary comparison: `14B both`**, with the same tools and the same tie rule.
- Secondary: the other systems in `council_report.py`. `4B both + think` isolates what Gemma adds. `4B both` isolates what thinking adds. `14B reason` is the 14B model without tools.

## Outcome

60 questions, graded automatically against one value each. Report correct answers, paired wins and losses, and the exact two-sided sign test. Claim that the council is better only if it wins more pairs and p < 0.05. Claim nothing stronger than "no difference detected" otherwise: 60 questions cannot establish equality. Also report accuracy on answers where members agreed.

No retries, exclusions or rule changes after the first final answer is scored. An answer key error found later is disclosed, with both scores. Interrupted jobs resume without repeating finished answers. Scores are not read until all systems are complete.

## Known limits

The 14B model belongs to an earlier generation than Qwen3.5 4B, so a council win would not separate orchestration from model age. The 14B model is not given thinking mode in the primary comparison, which favors the council. If time permits, add 14B thinking on its disputed questions as a descriptive upper bound. The questions have short checkable answers, five of six groups can be helped by a program, and open-ended writing is not tested. Times come from a shared 4-core server with parallel requests and are not laptop timings.
