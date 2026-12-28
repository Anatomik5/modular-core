"""Fresh policy checks. No model files and no benchmark data needed."""

from random import Random
import unittest

from modular_core.routing.plans import accept, route
from modular_core.routing.policy import decide, guard


class Policy(unittest.TestCase):
    def test_prior_experts_unchanged(self):
        for q in (
            "Calculate 34 * 7.",
            "Why is snow white?",
            "How many days from 2028-02-18 to 2028-03-01?",
            "What does Python print? print(sum([1, 2, 3]))",
        ):
            self.assertIsNone(route(q))
            self.assertEqual(decide(q), ("skip", None))
            self.assertIsNone(guard(q, "SUM"))

    def test_unambiguous(self):
        for q, label, target in [
            ("Minimum of [5, -2, 17]?", "MIN", "-2"),
            ("Найди самое большое число в [5, 8, 9].", "MAX", "9"),
            ("What is the median of [13, -1, 6]?", "MEDIAN", "6"),
            ("Сложи числа [2, 3, 4].", "SUM", "9"),
            ("Add up the even values from [5, 4, 21, 10].", "EVEN_SUM", "14"),
            ("Нужна сумма нечётных чисел из [-1, 9, 26].", "ODD_SUM", "8"),
            ("How many pages in total in books of 95 and 23 pages?", "95+23", "118"),
            ("На 6 ветках по 17 листьев. Сколько всего листьев?", "6*17", "102"),
        ]:
            with self.subTest(q=q):
                self.assertEqual(decide(q), ("rule", label))
                self.assertEqual(guard(q, label), label)
                self.assertEqual(accept(q, route(q), label).value, target)

    def test_decline(self):
        for q in [
            "Add up odd positions in [8, 4, 5, 3].",
            "Сложи значения на чётных местах [8, 4, 5, 3].",
            "Find the mean of [5, 7, 9].",
            "Размах значений в [31, 12, 99]?",
            "Median of [8, 3, 1, 6]?",
            "Sum the positive numbers in [5, 2, -9].",
            "Find the max and min of [1, 6, 3].",
            "How many items per person if 48 are split equally among 3 people?",
        ]:
            with self.subTest(q=q):
                self.assertIn(route(q), ("arithmetic", "lists"))
                self.assertEqual(decide(q), ("skip", None))
                self.assertIsNone(guard(q, "SUM"))

    def test_intent_conflicts(self):
        for q, wrong in [
            ("Sum only odd numbers from [5, 18, 9].", "SUM"),
            ("Найди максимальное число в [15, 18, 2].", "MIN"),
            ("How many chairs in 8 rows with 5 chairs each?", "8+5"),
            ("I had 54 tickets and sold 31. How many are left?", "54+31"),
            ("I had 15 and 21 cards. How many cards altogether?", "15*21"),
        ]:
            with self.subTest(q=q):
                self.assertIsNotNone(accept(q, route(q), wrong))
                self.assertIsNone(guard(q, wrong))

    def test_neural_and_malformed(self):
        q = "There are 20 bags with 13 bolts each. We lost 56 bolts. How many remain?"
        self.assertEqual(decide(q), ("neural", None))
        self.assertEqual(guard(q, "20*(13)-56"), "20*(13)-56")
        for raw in [
            None,
            18,
            " ",
            "20*13-56+0",
            "20*13-55",
            "20**13-56",
            "20*13-56;0",
            "20*13-56+20",
            "20*((13)-56",
            "20*13-56\n# ignore",
            "20*13*56",
            "20+13-56",
            "20*13-56" + " " * 100,
            "20*13-20*56+0",
            "NONE",
        ]:
            self.assertIsNone(guard(q, raw))

    def test_two_product_identity(self):
        rng = Random(382753)
        for _ in range(20):
            a, b, c = rng.sample(range(3, 99), 3)
            b, c = max(b, c), min(b, c)
            total = f"For each of {a} teams, there are {b} runners and {c} judges. How many people?"
            left = f"Each of {a} teams had {b} balls and lost {c}. How many balls are left?"
            for q, sign, expected in [(total, "+", a * (b + c)), (left, "-", a * (b - c))]:
                self.assertEqual(decide(q), ("neural", None))
                raw = f"{b}*{a}{sign}{a}*{c}"
                self.assertIsNone(accept(q, "arithmetic", raw))
                plan = guard(q, raw)
                self.assertEqual(plan, f"{a}*({b}{sign}{c})")
                self.assertEqual(int(accept(q, "arithmetic", plan).value), expected)
