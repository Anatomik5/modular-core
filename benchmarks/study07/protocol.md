# Trial 07 · Do routes save work, and does a reviewer improve long answers?

Fixed before any inference on `short.json` and `long_final.json`. An independent author wrote the questions and the checks. The implementer has not read them. `long_dev.json` is open and used for tuning the writing prompts only.

SHA-256:

- `short.json` `d08b2d80ac12a5c6c2b4dbc2e1ffcecfd89978c0e9ce63404edb17e4cc2caa58`
- `long_final.json` `cb6720257ea99feb1877dd900159aec3ba51bf4ad14be939a58af02c19eaa473`

Models, files, engine, temperature 0 and seed 36 are those of trial 06: Qwen3.5 4B (`four`) and Gemma 3 4B (`gemma`), Q4_K_M, CPU.

## Part A. Routes

60 short questions. `four` first sorts each question into compute, code, logic, fact or text.

- **General plan:** both methods of `four`, then its thinking, then both methods of `gemma`.
- **Routed plan:** the same, but for questions sorted as code or fact `gemma` comes before thinking. This order was chosen on trial 06 data, where it kept the score and spent fewer tokens.

Recommend the routes only if both hold: the routed plan loses at most one question more than it wins, and it spends at least 10% fewer tokens. Also report how often sorting is right, on these questions and on the 40 long ones.

## Part B. Reviewer

40 long tasks: 20 Python functions checked by hidden tests and 20 texts with several requirements checked by a program. A task counts only if everything passes.

- **Draft:** the first answer of `four`.
- **Cross review (primary):** `gemma` lists violations, `four` revises. No remarks or an incomplete revision keep the draft.
- **Self review (secondary):** the same with `four` as the reviewer.
- **Test run (secondary):** `four` copies the examples given in the request into assertions, the program runs, and `four` repairs failures at most twice: once quickly, then, if examples still fail, in its thinking mode (up to 6144 tokens). A repair is kept only if fewer examples fail. Texts and requests without examples keep the draft.

Recommend a check only if it wins more tasks than it loses with an exact two-sided sign test p < 0.05. If it wins more without reaching that, call the result unproven and leave it off. If neither qualifies, the draft stays the default.

**Amendment before any inference on the hidden questions.** The first pass on `long_dev.json` showed reviewers thinking aloud up to their token cap, and all four functions failing on defects that a run would reveal, for d01 the very example in its request. The review prompt was shortened and the test run was added. A second open pass showed the run finding real defects in three of four functions, but quick repair fixing only one, so the thinking repair was added. That first pass is in the git history of this folder, graded 2/8 for the draft, 3/8 for cross review and 2/8 for self review.

**Early stop, recorded before any score was read.** At the owner's request the short questions of part A were stopped unfinished because the run cost more hours than the answer is worth. Part A has no result and the routes stay off. Only the finished pieces are scored, once: all of part B and the sorting.

## Rules

No retries, exclusions or changes after the first score. An answer key or check found wrong later is disclosed with both scores. Interrupted jobs resume without repeating finished answers. Scores are read after both parts are complete. 60 and 40 tasks can only show large effects.
