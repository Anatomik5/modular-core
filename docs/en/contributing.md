[Русский](../../CONTRIBUTING.md) · **English** · [Deutsch](../de/contributing.md) · [简体中文](../zh-CN/contributing.md)

[Overview](README.md)  ·  [Roadmap](roadmap.md)  ·  [Architecture](architecture.md)  ·  [Modules](modules.md)  ·  [Benchmarks](benchmarks.md)  ·  **Contributing**

# Contributing

Start with a reproducible failure or a measurable constraint. Include a minimal example, expected behavior, scope and verification steps in the issue. Remove personal details, model paths and secrets.

## In scope

- Lower resource use at comparable quality.
- Better answers on a testable task family.
- Easier component replacement or removal.
- Fixes to routing and data isolation.

Keep domain-specific rules in modules. Integrating a provider must not require a special case in the bus, a hidden network call or mandatory retraining.

## Before closing an issue

1. Reproduce the failure before the fix. Add a regression test and a control where the module should abstain.
2. Run `python -m unittest discover -s tests` and check behavior with the module disabled.
3. Compare the patch against the original scope and independently verify the result on fresh inputs.
4. Attach results and a link to the change. Open a follow-up only for a reproducible failure.

For quality comparisons, freeze weights, runtime parameters, questions and scoring before the run. Separate training, calibration and final evaluation. Compare identical requests against a standalone model. Account for losses, switching time and weight memory. Fixed examples stay in the regression suite.

Keep all four documentation versions and their page links aligned. Retain the translation notices in German and Chinese.
