"""Property checks against direct integer calculations on fresh small cases."""

import random
import statistics
import unittest
from modular_core.routing.plans import accept


class Boundaries(unittest.TestCase):
    def test_derived_operations(self):
        gen = random.Random(773273)
        for _ in range(40):
            a, b, k = gen.sample(range(2, 990), 3)
            q = f"Each carton holds {a} red and {b} green chips. How many chips in {k} cartons?"
            plan = f"({a}+{b})*{k}"
            self.assertEqual(int(accept(q, "arithmetic", plan).value), k * (a + b))
            self.assertIsNone(accept(q, "arithmetic", f"({a}+{b})*{k+1}"))
            self.assertIsNone(accept(q, "arithmetic", plan + "+0"))

    def test_integer_lists(self):
        gen = random.Random(337279)
        for _ in range(36):
            xs = [gen.randint(-990, 990) for _ in range(gen.choice([3, 5, 7, 9]))]
            for label, expected in [
                ("MEDIAN", statistics.median(xs)),
                ("EVEN_SUM", sum(x for x in xs if not x & 1)),
                ("ODD_SUM", sum(x for x in xs if x & 1)),
            ]:
                q = f"Select {label} on {xs}."
                self.assertEqual(int(accept(q, "lists", label).value), expected)
