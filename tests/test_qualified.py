"""Synthetic matched grades and fake model files. No local server needed."""

from contextlib import redirect_stdout
from dataclasses import replace
import hashlib
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from modular_core.pipeline import SYSTEM
from modular_core.qualified import Profile, QualifiedPipeline, qualify
from modular_core.qualified.__main__ import main
from modular_core.runtime import LocalModels


def marks(bits):
    return list(map(int, bits))


BASE = marks("11100000")
PASS = marks("11111000")
PEAKS = {"base": 4500, "code_model": 4000, "math_model": 3700}
GRADES = {
    "code": {"base": BASE, "code_model": PASS},
    "math": {"base": BASE, "math_model": PASS},
}


class Eligibility(unittest.TestCase):
    def test_cutoffs(self):
        for base, other, ok in [
            ("11000000", "11110000", False),  # not five correct
            ("11110000", "11111000", False),  # insufficient gain
            ("11100000", "10011110", False),  # two regressions
            ("11100000", "11011100", True),  # one regression allowed
            ("11100000", "11111000", True),  # exact minimum
            ("11111110", "11111111", False),  # no automatic promotion
        ]:
            with self.subTest(base=base, other=other):
                p = qualify(
                    "a", {"a": 9, "b": 9}, {"math": {"a": marks(base), "b": marks(other)}}, 9
                )
                self.assertEqual(p.winners, {"math": "b"} if ok else {})

    def test_ranking(self):
        grades = {
            "base": BASE,
            "expensive": marks("11111111"),
            "first": PASS,
            "better": marks("11111100"),
            "regression": marks("11011110"),
            "zz": marks("11111100"),
            "aa": marks("11111100"),
        }
        peaks = dict(base=8, expensive=10, first=6, better=9, regression=4, zz=8, aa=8)
        for order in (grades, dict(reversed(grades.items()))):
            p = qualify("base", peaks, {"math": order}, 9)
            self.assertEqual(p.winners, {"math": "aa"})
        self.assertEqual(
            qualify("base", peaks, {"math": grades}, 10).winners, {"math": "expensive"}
        )
        with self.assertRaises(ValueError):
            qualify("base", peaks, {"math": grades}, 7)

    def test_reject_invalid_evidence(self):
        for bad in [BASE[:-1], BASE + [0], ["1"] * 8, [True] + BASE[1:], [1.0] * 8, [2] * 8, None]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                qualify("base", PEAKS, {"math": {"base": BASE, "math_model": bad}}, 5000)
        for peaks, scores, cap in [
            (PEAKS, {}, 5000),
            (PEAKS, {"code": {"code_model": PASS}}, 5000),
            (PEAKS, {"code": {"base": BASE, "unknown": PASS}}, 5000),
            ({**PEAKS, "../evil": 12}, GRADES, 5000),
            ({**PEAKS, "code_model": float("nan")}, GRADES, 5000),
            ({**PEAKS, "math_model": True}, GRADES, 5000),
            (PEAKS, GRADES, float("inf")),
            (PEAKS, GRADES, 0),
        ]:
            with self.subTest(cap=cap), self.assertRaises(ValueError):
                qualify("base", peaks, scores, cap)

    def test_profile_roundtrip_and_isolation(self):
        source = {"code": {"base": BASE[:], "code_model": PASS[:]}}
        peaks = PEAKS.copy()
        p = qualify("base", peaks, source, 5000)
        source["code"]["base"][4] = 1
        peaks["code_model"] = 6000
        p.winners.clear()
        exported = p.to_dict()
        copy = Profile.from_dict(json.loads(json.dumps(exported)))
        exported["scores"]["code"]["base"][4] = 1
        self.assertEqual(copy, p)
        self.assertEqual(p.winners, {"code": "code_model"})
        # A missing InitVar raises TypeError since Python 3.13, ValueError before.
        with self.assertRaises((TypeError, ValueError)):
            replace(p, base="another")
        with self.assertRaises((TypeError, ValueError)):
            replace(p, budget_mib=1)
        with self.assertRaises(ValueError):
            Profile.from_dict({**exported, "winners": {"math": "code_model"}})
        with self.assertRaises(ValueError):
            Profile.from_dict({**exported, "schema": "unknown"})


class Dispatch(unittest.TestCase):
    def setUp(self):
        self.profile = qualify("base", PEAKS, GRADES, 5000)
        self.app = QualifiedPipeline(self.profile)

    def test_languages(self):
        for text in [
            "What does Python range(0) yield?",
            "Объясни код на JavaScript.",
            "SELECT name FROM users",
            "What is a class in Java?",
        ]:
            self.assertEqual(self.app.route(text).alias, "code_model")
        for text in [
            "Вычисли 72/8.",
            "What is 120 + 26?",
            "Find the area of a circle of radius 9.",
            "14-2",
        ]:
            self.assertEqual(self.app.route(text).alias, "math_model")
        for text in [
            "Explain water vapor.",
            "Translate this Python example.",
            "Почему идёт дождь?",
            "Calculate a percentage using Python.",
            "Реши уравнение в Python.",
            "What is a python snake?",
            "Can a python swallow a dog?",
            "Write the ISO code for France.",
            "Сколько стоил билет в 1995 году?",
            "Кто открыл интеграл?",
        ]:
            self.assertEqual(self.app.route(text).alias, "base")

    def test_unqualified_domain_still_counts_as_mixed(self):
        p = qualify("base", PEAKS, {"math": GRADES["math"]}, 5000)
        app = QualifiedPipeline(p)
        d = app.route("SQL code to compute the average of 8 numbers.")
        self.assertEqual((d.alias, d.reason), ("base", "mixed"))
        self.assertEqual(app.route("Explain SQL.").reason, "not_qualified")
        self.assertEqual(QualifiedPipeline(p, roles={}).route("Calculate 5+6.").alias, "base")

    def test_one_unmodified_call(self):
        pool = Mock()
        pool.complete.return_value = {"text": "  25 cm", "tokens": 4, "stop": "eos"}
        app = QualifiedPipeline(self.profile, pool)
        q = "Calculate 4 + 2."
        reply = app.answer(q)
        pool.complete.assert_called_once_with("math_model", SYSTEM, q, max_tokens=96)
        self.assertEqual(reply["text"], "  25 cm")
        self.assertEqual(reply["decision"]["domain"], "math")
        pool.complete.reset_mock()
        pool.complete.side_effect = MemoryError("model failed")
        with self.assertRaises(MemoryError):
            app.answer(q)
        pool.complete.assert_called_once()

    def test_validate_input_before_predicate(self):
        classifier = Mock()
        pool = Mock()
        app = QualifiedPipeline(self.profile, pool, roles={"code": classifier})
        with self.assertRaises(ValueError):
            app.answer("private notes")
        classifier.assert_not_called()
        pool.complete.assert_not_called()

    def test_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / "profile.json"
            file.write_text(json.dumps(self.profile.to_dict()), encoding="utf8")
            out = StringIO()
            with (
                patch.object(
                    sys, "argv", ["qualified", "Сколько будет 6+7?", "--profile", str(file)]
                ),
                redirect_stdout(out),
            ):
                main()
            self.assertEqual(json.loads(out.getvalue())["decision"]["alias"], "math_model")


class Pinning(unittest.TestCase):
    def test_weights_and_shards(self):
        with tempfile.TemporaryDirectory() as temp:
            files = [
                Path(temp) / f
                for f in ["big.gguf", "m-00001-of-00002.gguf", "m-00002-of-00002.gguf"]
            ]
            sums = []
            for i, file in enumerate(files):
                data = f"fake-{i}".encode()
                file.write_bytes(data)
                sums.append(hashlib.sha256(data).hexdigest())
            paths = {"base": files[0], "math_model": files[1]}
            p = qualify(
                "base",
                PEAKS,
                {"math": GRADES["math"]},
                5000,
                hashes={"base": sums[0], "math_model": sums[1:], "code_model": "a" * 64},
            )
            self.assertEqual(Profile.from_dict(p.to_dict()), p)
            p.verify_files(paths)
            with self.assertRaises(ValueError):
                p.verify_files(dict(paths, math_model=files[2]))
            pool = LocalModels("unused", paths)
            app = QualifiedPipeline(p, pool)
            with patch.object(pool, "complete", return_value={"text": "2"}) as complete:
                app.answer("Calculate 1 + 1.")
                files[2].write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    app.answer("Calculate 1 + 2.")
                complete.assert_called_once()

    def test_bad_hashes(self):
        for hashes in ({}, {"base": "a" * 64}, dict.fromkeys(PEAKS, "xyz")):
            with self.assertRaises(ValueError):
                qualify("base", PEAKS, GRADES, 5000, hashes=hashes)
        with self.assertRaises(ValueError):
            qualify("base", PEAKS, GRADES, 5000).verify_files({})
