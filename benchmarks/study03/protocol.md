# Trial 03 · Does a guided 4B beat an unaided 8B?

One primary comparison, guided 4B against plain 8B on **all 32** new cases. Four main arms are Qwen3.5 4B and Qwen3 8B, each plain and guided. Report exact numbers of fully correct answers, paired wins, losses and ties. A higher count is a sample win. Require a two-sided exact sign test below .05 excluding ties for evidence of a difference under the paired-test assumptions. The cases are intentionally selected, not a random sample of chats. No inference to arbitrary conversations or larger models.

## Holdout

An independent author supplies 32 new bilingual questions and references without looking at the new implementation. The implementer does not see the test questions, control outputs or grades. Freeze the data, baseline application and runner before the first control request. Develop and review the extension separately on development examples only. Freeze it before running guided inference. No training, fitting to these questions, prompt changes, answer retries or exclusions. Disclose these items as regression tests afterward.

The task suite includes 18 everyday numerical questions (six per specialist). A transfer and control suite includes six challenging or ambiguous cases, four older capabilities and four unrelated questions. Half of each group is Russian and half English. Report each suite and their combined count. Neither suite uses sensor inputs. There are no hidden labels passed to the app. The 18/32 mix favors the extension. A small number of examples per group limits interpretation.

## Matched controls and diagnostics

Run plain and the previous specialist configuration (d6b995b) first, then the new guided configuration. Also grade the unedited guided writer output. These extra profiles isolate the change in routing and extraction together, and the additional effect of verification. Keep every original response and all changes. No second model call to verify. Count changes that rescue or spoil an answer. Report tool coverage and false activations on controls separately. These are secondary descriptions only.

Use the same local files as trial 02, the same system instruction, context 512, seed 36, temperature zero, no prompt cache or reasoning mode and at most 96 generated tokens per call. Disable neural planning. A fixed shuffle (seed 60333) is shared by both sizes. Use one CPU-only server at a time, 50% CPU ceiling, Windows Job commit cap of 512 MiB plus mapped weights. First run 8B then 4B for controls, reverse for guided. Start each session with an unscored cold request. For the same model and question, identical final inputs including tool records reuse one generation across profiles and stages. Alternate control order. No reuse across different cases or model sizes.

Timing estimates combine actual prompt preparation, generation with transport, and where applicable postprocessing. Different sessions and shared generations rule out precise speed comparisons. Sample aggregate working sets at about 50 ms intervals including file mappings. This is not a measure of private allocation or a per-profile memory delta.

## Masked evaluation

If a question does not explicitly require an explanation, an unambiguous correct result suffices. An omitted unit is acceptable only when unambiguous from the request. An answer in hours and minutes must supply both parts if both were requested. Any explanation supplied must be materially correct.

Randomly code distinct answer texts within each case and present them with the question and rubric but without model, profile, record or timing labels. Two independent reviewers score each text 0/1. Require the requested result, all requested parts and no materially false reasoning. Do not grade style or penalize brevity alone. A truncated answer must already be complete. Resolve disagreements while masked and commit scores before decoding. Wording may still reveal a calculation or correction. Report agreement. Preserve the masked options and verify the one-to-one mapping on replay.
