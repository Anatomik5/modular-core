import unittest

from modular_core.council import Council, Step, Vote, default_plan, sandbox, tally, vote
from modular_core.council.values import canon, final, same


class Fake:
    def __init__(self, replies):
        self.replies, self.calls = replies, []

    def complete(self, alias, system, prompt, max_tokens, temperature, seed, thinking):
        method = "think" if thinking else "code" if "```python" in system else "reason"
        self.calls.append((alias, method))
        reply = self.replies[alias, method]
        if isinstance(reply, Exception):
            raise reply
        return {"text": reply, "tokens": 5, "stop": "eos"}


def program(value):
    return f"```python\nprint({value})\n```"


class Values(unittest.TestCase):
    def test_equivalent_forms(self):
        for a, b in [
            ("50 минут", "50"), ("**7,5**", "7.5"), ("12,500", "12500"), ("12 500 ₽", 12500),
            ("0.5", "1/2"), (r"$\frac{3}{4}$", "0.75"), ("−6.", "-6"), ("«Лена».", "лена"),
            (r"\boxed{42}", "42"), ("120 m²", "120 m²"),
        ]:
            with self.subTest(a=a):
                self.assertTrue(same(canon(a), canon(b)))

    def test_different_forms(self):
        for a, b in [("50", "51"), ("10:42", "10"), ("1, 2", "1"), ("1.5", "15"), ("[2, 2]", "2")]:
            with self.subTest(a=a):
                self.assertFalse(same(canon(a), canon(b)))
        self.assertFalse(same(None, None))

    def test_only_marked_answers(self):
        self.assertEqual(final("ANSWER: 3\nWait.\n**ОТВЕТ:** 50 минут"), "50")
        self.assertEqual(final("Bats."), "bats")
        self.assertIsNone(final("It is probably 50."))


class Sandbox(unittest.TestCase):
    def test_runs_calculation(self):
        source = sandbox.extract("Text\n```python\nimport math\nprint(math.comb(5, 2))\n```")
        self.assertEqual(sandbox.run(source), ("10", "ok"))

    def test_refusals(self):
        for source in [
            "import os", "import statistics; statistics.sys.modules", "open('x')",
            "().__class__", "from random import _os", "from statistics import sys",
            "__import__('os')", "import sqlite3", "print(", "getattr(1, 'real')",
        ]:
            with self.subTest(source=source):
                self.assertIsNotNone(sandbox.check(source))

    def test_limits(self):
        self.assertEqual(sandbox.run("while True: pass", 1)[0], None)
        self.assertEqual(sandbox.run("print('x' * 10000)"), (None, "output"))
        self.assertEqual(sandbox.run("1/0"), (None, "error"))
        self.assertEqual(sandbox.run("x = 1"), (None, "empty"))


class Decisions(unittest.TestCase):
    plan = default_plan("a", "b", think=False)

    def test_agreement_stops_early(self):
        models = Fake({("a", "reason"): "ANSWER: 4", ("a", "code"): program(4)})
        result = Council(models, self.plan).solve("q")
        self.assertEqual((result["answer"], result["agreed"]), ("4", True))
        self.assertEqual(len(models.calls), 2)

    def test_disagreement_calls_second_model(self):
        models = Fake({
            ("a", "reason"): "ANSWER: 5", ("a", "code"): program(4),
            ("b", "reason"): "ANSWER: 4", ("b", "code"): program(9),
        })
        result = Council(models, self.plan).solve("q")
        self.assertEqual((result["answer"], result["support"]), ("4", 2))

    def test_thinking_settles_before_the_second_model(self):
        models = Fake({
            ("a", "code"): program(4), ("a", "reason"): "ANSWER: 5", ("a", "think"): "ANSWER: 5",
        })
        result = Council(models, default_plan("a", "b")).solve("q")
        self.assertEqual((result["answer"], result["agreed"]), ("5", True))
        self.assertEqual([m for _, m in models.calls], ["code", "reason", "think"])

    def test_tie_goes_to_the_program(self):
        models = Fake({("a", "code"): program(4), ("a", "reason"): "ANSWER: 5"})
        result = Council(models, default_plan("a", think=False)).solve("q")
        self.assertEqual((result["answer"], result["agreed"]), ("4", False))

    def test_exact_solver_needs_no_model(self):
        solvers = {"none": lambda q: None, "six": lambda q: "6"}
        result = Council(None, self.plan, solvers=solvers).solve("q")
        self.assertEqual((result["answer"], result["votes"][0].alias), ("6", "six"))
        with self.assertRaises(ValueError):
            Council(None, ())

    def test_failures_abstain(self):
        models = Fake({
            ("a", "reason"): "ANSWER: 5", ("a", "code"): "no program",
            ("b", "reason"): RuntimeError(), ("b", "code"): "```python\n1/0\n```",
        })
        result = Council(models, self.plan).solve("q")
        self.assertEqual((result["answer"], result["agreed"]), ("5", False))
        self.assertEqual(result["votes"][3].status, "RuntimeError")

    def test_truncated_reply_never_votes(self):
        cut = {"text": "ANSWER: 5", "tokens": 9, "stop": "limit"}
        self.assertIsNone(vote(Step("a", "reason"), cut).value)

    def test_program_without_solution_abstains(self):
        reply = {"text": program("None"), "tokens": 9, "stop": "eos"}
        self.assertEqual(vote(Step("a", "code"), reply).status, "no_solution")

    def test_tally(self):
        votes = [Vote("a", "reason", v, "ok") for v in ("1", None, "2")]
        self.assertEqual(tally(votes), ("1", 1))
        self.assertEqual(tally([]), (None, 0))
        with self.assertRaises(ValueError):
            Step("a", "guess")


if __name__ == "__main__":
    unittest.main()
