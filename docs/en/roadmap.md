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

## Next

1. **Finish trial 06** and publish the result, whatever it is.
2. **Choose the members.** A new model stays if it fixes more answers than it breaks on new questions.
3. **Bound the wait.** Measure how much thinking time actually pays off.
4. **Test on Windows** with real models.

Every comparison uses questions that were not used for tuning. Rules are fixed in advance, and the large model gets the same tools.
