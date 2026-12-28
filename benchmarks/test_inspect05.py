"""Regression checks against the public trial 05 data."""

import json
import unittest

from .inspect05 import FINAL, compare, read


class TestReader(unittest.TestCase):
    def test_assignments(self):
        cases = read()
        result = compare(cases)
        published = json.loads((FINAL / "summary.json").read_bytes())
        self.assertEqual({q: c["routes"] for q, c in cases.items()}, published["routes"])
        for arm, values in result["arms"].items():
            self.assertEqual(values["correct"], published["arms"][arm]["total"])
            self.assertEqual(values["writers"], published["arms"][arm]["used"])

    def test_best_available_excludes_reference(self):
        result = compare(read())
        self.assertEqual(result["specialist_rescues"], ["f05"])
        self.assertEqual(result["best_recorded_without_14b"], 19)
        self.assertEqual(result["ungated_switches_in_question_order"], 16)
        self.assertEqual(result["ungated_losses"], ["f01", "f02", "f06", "f09", "f11"])

    def test_unselected_diagnostics_count_only_for_hindsight(self):
        cases = read()
        cases["f13"]["answers"]["math7"]["grade"] = 1
        cases["f13"]["answers"]["eight"]["grade"] = 0
        result = compare(cases)
        self.assertEqual(result["specialist_rescues"], ["f05", "f13"])
        self.assertEqual(result["ungated_fixes"], ["f05"])
