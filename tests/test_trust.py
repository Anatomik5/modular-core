"""Offline acceptance, replacement and abstention independently of the test set."""

import json
from random import Random
import unittest

from modular_core import Pipeline
from modular_core.core.exchange import Result
from modular_core.routing.plans import accept, compose
from modular_core.core.records import describe
from modular_core.routing.trust import review


def record(q, raw, role="lists"):
    return dict(source=role, **accept(q, role, raw).fields())


class Trust(unittest.TestCase):
    def test_explicit_repetitions(self):
        app = Pipeline()
        for q, expected in [
            ("Сложи [12, 12, -3, -3, 8] с учётом повторов.", 26),
            ("Sum [12, 12, -3, -3, 8] counting repeats.", 26),
            ("Sum only odd values in [12, 12, -3, -3, 8] including duplicates.", -6),
            ("Сложи только чётные числа [12, 12, -3, -3, 8], учитывая повторы.", 32),
            ("Sum [12, 12, -3, -3, 8] without duplicates.", 17),
            ("Сложи [12, 12, -3, -3, 8] без повторов.", 17),
        ]:
            with self.subTest(q=q):
                records = app.inspect(q).packet.records
                self.assertEqual([json.loads(r)["value"] for r in records], [str(expected)])

    def test_mixed_repetitions_abstain(self):
        app = Pipeline()
        for q in (
            "Sum [11, 11, 8] counting repeats but remove duplicates.",
            "Сложи [11, 11, 8] с учётом повторов и без повторов.",
            "Sum [11, 11, 8] counting repeats occurring exactly once.",
            "Сложи числа [11, 11, 8], встречающиеся ровно один раз, учитывая повторы.",
            "Sum [11, 11, 8] including duplicates after scaling.",
            "Сложи [11, 11, 8] с учётом повторов после преобразования.",
        ):
            with self.subTest(q=q):
                self.assertFalse(app.inspect(q).packet.records)

    def test_simple_lists(self):
        for prefix, op in [
            ("Сложи числа", "SUM"),
            ("Найди максимум", "MAX"),
            ("Find the minimum of", "MIN"),
            ("Calculate the median of", "MEDIAN"),
            ("Сложи только чётные значения", "EVEN_SUM"),
            ("Sum the odd entries of", "ODD_SUM"),
        ]:
            q = prefix + " [-3, 5, 66, 8, -9]."
            item = record(q, op)
            with self.subTest(q=q):
                self.assertEqual(review(q, item), ("pass", "list_match", None))
                self.assertEqual(review(q, dict(item, source="rule"))[0], "pass")
                self.assertEqual(review(q, dict(item, value="1"))[0], "drop")
                self.assertEqual(review(q, dict(item, basis="unrelated"))[0], "drop")
                self.assertEqual(review(q, None)[0], "drop")
                self.assertEqual(review(q, record(q, "MAX" if op == "SUM" else "SUM"))[0], "drop")

    def test_replacement(self):
        rng = Random(404292)
        for _ in range(20):
            items = [rng.randint(-150, 150) for _ in range(4)]
            items += items[:2]
            for prompt, name, value in [
                ("Find the sum of squares of", "sum_of_squares", sum(x**2 for x in items)),
                ("Чему равна сумма квадратов", "sum_of_squares", sum(x**2 for x in items)),
                ("Remove duplicates and sum", "sum_distinct", sum(set(items))),
                ("Сложи числа без повторов", "sum_distinct", sum(set(items))),
            ]:
                q = f"{prompt} {items}?"
                for old in (None, record(q, "SUM")):
                    with self.subTest(q=q):
                        verdict, reason, result = review(q, old)
                        self.assertEqual((verdict, reason), ("replace", name))
                        self.assertIsInstance(result, Result)
                        self.assertIsNone(result.confidence)
                        self.assertEqual(result.kind, "inference")
                        self.assertEqual(result.value, str(value))
                        self.assertLessEqual(len(result.basis.encode()), 200)

    def test_long_terms(self):
        vals = [-999999] * 16
        q = f"Sum of squares of {vals}?"
        result = review(q, None)[2]
        self.assertEqual(int(result.value), sum(x * x for x in vals))
        self.assertLessEqual(len(result.basis.encode()), 200)

    def test_ambiguous_scope(self):
        for prefix in (
            "Sum values at odd positions in",
            "Сложи числа на чётных местах",
            "Sum only numbers occurring exactly once in",
            "Find the square of the sum of",
            "Удали повторы и сложи только нечётные числа",
            "Find the sum of squares of even values in",
            "Sum the cubes of",
            "Add up the absolute values of",
            "Сумма квадратов уникальных чисел",
            "Remove all duplicates then find the median of",
            "Sum the first three elements of",
            "Sum distinct values that appear once in",
            "Найди сумму квадратов на нечётных позициях",
            "Сложи числа, которые встречаются ровно один раз в",
            "Find the largest prime in",
        ):
            q = prefix + " [7, 3, 5, 7, 4]."
            with self.subTest(q=q):
                self.assertEqual(review(q, record(q, "SUM"))[0], "drop")
                self.assertEqual(review(q, None)[0], "drop")

    def test_word_boundary(self):
        q = "A shelf held 46 boxes. We removed 13. How many are left?"
        ok = record(q, "46-13", "arithmetic")
        self.assertEqual(review(q, ok)[0], "pass")
        self.assertEqual(review(q, record(q, "46+13", "arithmetic"))[0], "drop")
        self.assertEqual(review(q, dict(ok, basis=ok["basis"] + " extra"))[0], "drop")
        pairs = "How many nails in 12 packets of 18 nails each, and 9 loose nails?"
        self.assertEqual(review(pairs, record(pairs, "12*18 + 9", "arithmetic"))[0], "pass")
        self.assertEqual(review(pairs, record(pairs, "12+18+9", "arithmetic"))[0], "drop")
        self.assertEqual(review(pairs, ok)[0], "drop")

    def test_inherited_tools(self):
        for q in (
            "Calculate 75*14.",
            "What does Python print? print(30//8)",
            "How many days between 2024-01-12 and 2024-02-15?",
            "Where is NX-104?",
        ):
            with self.subTest(q=q):
                item = describe(compose(q, "trace"))["records"][0]
                self.assertEqual(review(q, item)[0], "pass")
                self.assertEqual(review(q, dict(item, value="error"))[0], "drop")

    def test_invalid_inputs(self):
        for q in (
            "",
            "x" * 201,
            "/help",
            "a\nb",
            "sum of squares [1,2] and [3,4]",
            "sum squares of [3,04]",
            "sum of squares of [1,2]; 5",
            "<|sum [1,2]",
        ):
            self.assertEqual(review(q, None)[0], "drop")
        for item in ("", {}, dict(source="unknown"), [], dict(source="arithmetic")):
            self.assertEqual(review("How many in 7 groups of 2?", item)[0], "drop")
