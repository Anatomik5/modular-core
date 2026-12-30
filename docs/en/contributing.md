[Русский](../../CONTRIBUTING.md) · **English**

[Overview](README.md)  ·  [Roadmap](roadmap.md)  ·  [Architecture](architecture.md)  ·  [Benchmarks](benchmarks.md)  ·  **Contributing**

# Contributing

Start with a reproducible failure or a measurable constraint. Include a minimal example, expected behavior, scope and verification steps in the issue. Remove personal details, model paths and secrets.

## In scope

- Lower resource use at comparable quality.
- Better answers on a testable task family.
- Easier component replacement or removal.
- Fixes to answer comparison and model launching.

New models, methods and calculators plug in without changes to `Council`. Hidden network calls are not allowed.

## Before closing an issue

1. Reproduce the failure before the fix. Add a regression test and a control where the new part should decline.
2. Run `python -m unittest discover -s tests` and check behavior without the new part.
3. Compare the patch against the original scope and independently verify the result on fresh inputs.
4. Attach results and a link to the change. Open a follow-up only for a reproducible failure.

Large trials are only for releases and claims about quality. Tests are enough for an ordinary change. Check a new order of attempts on recorded replies with `benchmarks/council_report.py`, and a new model prompt on about 10 open tasks.

For quality comparisons, freeze weights, runtime parameters, questions and scoring before the run. Separate training, calibration and final evaluation. Compare identical requests against a standalone model. Account for losses, switching time and weight memory. Fixed examples stay in the regression suite.

Keep the Russian and English documentation aligned.
