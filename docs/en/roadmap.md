[Русский](../../ROADMAP.md) · **English**

[Overview](README.md)  ·  **Roadmap**  ·  [Architecture](architecture.md)  ·  [Benchmarks](benchmarks.md)  ·  [Contributing](contributing.md)

# Roadmap

**Goal:** get answers on an ordinary computer that match a model too large to fit on it. Speed is secondary, but the wait must stay reasonable.

## What the trials showed

| Trial | Finding |
|---|---|
| 03 | Exact tools help: the 4B model rose from 19 to 25 out of 32 (p = 0.065). |
| 04 | Hints from small models hurt: the score fell from 23 to 19 out of 48. Members therefore no longer see each other's answers. |
| 05 | Replacing the model with a specialist gained nothing. Replies were capped at 96 tokens, so the question of specialists remains open. |
| 06 | The 4B council solved 53 of 60, the 14B model with the same tools 49 (p = 0.39). An advantage is not proven. Thinking on disputed questions helped most: 42 → 52. |
| 07 | Reviews and repairs did not improve long answers: 11–14 of 40 against 13. Running the examples finds errors, but the 4B model cannot repair them. |

## Next

1. **Strengthen the second member.** Gemma 3 4B added one question out of 60. A new model stays if it fixes more answers than it breaks on new questions.
2. **Learn to repair programs.** Seed-Coder writes better than the 4B model (9 functions of 20 against 4), but hardly any model fixes the errors a run finds.
3. **Test the advantage on a larger set.** At this gap 60 questions are too few, several hundred are needed. The 14B model should get thinking as well.
4. **Test on Windows** with real models.

Every comparison uses questions that were not used for tuning. Rules are fixed in advance, and the large model gets the same tools.
