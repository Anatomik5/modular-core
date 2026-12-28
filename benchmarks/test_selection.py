"""Trial 05 controls, with synthetic profiles and no model calls."""

import unittest
from unittest.mock import patch

from modular_core.qualified import QualifiedPipeline, qualify
from . import selection as trial
from .selection_report import sheet


class Dispatch(unittest.TestCase):
    def make(self, passed):
        bits = [1, 1, 1, 0, 0, 0, 0, 0]
        other = [1, 1, 1, 1, 1, 0, 0, 0] if passed else bits.copy()
        return qualify(
            base="eight",
            peaks={"eight": 4000, "code7": 3900, "math7": 3900},
            budget_mib=7500,
            scores={
                "code": {"eight": bits, "code7": other},
                "math": {"eight": bits, "math7": bits},
            },
        )

    def test_control(self):
        q = "In Python, what is len([])?"
        for passed in (True, False):
            app = QualifiedPipeline(self.make(passed))
            routes, decision, _ = trial.route(app, q)
            self.assertEqual(routes["base"], "eight")
            self.assertEqual(routes["reference"], "fourteen")
            self.assertEqual(routes["ungated"], "code7")
            self.assertEqual(routes["qualified"], "code7" if passed else "eight")
            self.assertEqual(decision["alias"], routes["qualified"])

    def test_labels_do_not_change_routing(self):
        for domain in ("general", "math", "code"):
            row = dict(id="x", group=domain, question="How do rainbows form?")
            with (
                patch.object(trial, "cases", return_value=[row]),
                patch.object(trial, "profile", return_value=self.make(True)),
            ):
                requests = [d for d, _ in trial.schedule(trial.FINAL)]
            selected = {a: r["alias"] for r in requests for a in r["arms"]}
            self.assertEqual(
                selected,
                dict(base="eight", reference="fourteen", ungated="eight", qualified="eight"),
            )
            self.assertTrue(
                all(
                    r["prompt"] == row["question"] and r["system"] == trial.SYSTEM for r in requests
                )
            )
            if domain != "general":
                self.assertTrue(any(not r["arms"] for r in requests))

    def test_mask_identical_and_remapped(self):
        data = {
            ("x", a): dict(reply=dict(text="equal" if a != "fourteen" else "other"))
            for a in trial.ALIASES
        }
        rows = {"x": dict(question="A sample")}
        refs = {"x": "a"}
        batch, key = sheet(data, rows, refs)
        self.assertEqual(len(batch[0]["options"]), 2)
        self.assertEqual(sheet(data, rows, refs, key), (batch, key))
        key["x"]["fourteen"] = key["x"]["eight"]
        with self.assertRaises(ValueError):
            sheet(data, rows, refs, key)
