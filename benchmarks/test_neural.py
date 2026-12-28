"""Synthetic trials. No local weights or network."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import neural as runner
from . import neural_report as stats


class Replay(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.rows = [
            dict(id="x1", question="Why do birds migrate?", group="knowledge", lang="en"),
            dict(id="x2", question="Python output for bool([])?", group="code", lang="en"),
            dict(id="x3", question="Вычисли 41 + 26.", group="math", lang="ru"),
        ]
        for m in (runner, stats):
            self.enterContext(patch.object(m, "cases", return_value=self.rows))
        self.enterContext(patch.object(stats, "STUDY", self.out))
        self.enterContext(patch.object(stats, "verify"))
        runner.write_new(self.out / "rubrics.json", {r["id"]: "ok" for r in self.rows})

    def simulate(self):
        # Exercise real routing, log grouping and replay using a fake session.
        class Sim:
            def __init__(self, alias):
                self.alias = alias

            def complete(self, alias, system, prompt, max_tokens):
                text = "ok" if alias == "eight" or "Tool records" in prompt else "incorrect"
                if alias == "coder":
                    text = "SKIP"
                if alias == "reasoner":
                    text = "Look for seasonal food."
                return dict(text=text, tokens=4, stop="eos")

        class Sample:
            samples = 10
            rss = 1456
            server = 1400

        def start(session):
            session.pool = Sim(session.alias)
            session.peak = Sample()
            session.cold.append(2)
            session.log = session.stack.enter_context(session.path.open("a", encoding="utf8"))

        class Weight:
            st_size = 10**20

            def stat(self):
                return self

        class Pool:
            _models = {"eight": Weight()}

        with patch.object(runner.Session, "start", start):
            data = runner.batch(self.out, Pool())
        runner.write_new(
            self.out / "post.json", {q + "_" + a: info["post_ms"] for (q, a), info in data.items()}
        )
        stats.mask(self.out)
        grades = {
            k: int(text == "ok")
            for row in runner.read(self.out / "blind.json")
            for k, text in row["options"].items()
        }
        runner.write_new(
            self.out / "reviews.json", dict(first=grades, second=grades, adjudication={})
        )

    def test_paired(self):
        self.simulate()
        summary = stats.report(self.out)
        self.assertEqual(summary["coverage"]["reasoner"]["delivered"], ["x1"])
        self.assertEqual(summary["coverage"]["coder"]["planned"], ["x2"])
        self.assertEqual(summary["coverage"]["coder"]["delivered"], [])
        self.assertEqual(summary["neural"]["wins"], ["x1"])
        self.assertEqual(summary["primary"]["losses"], ["x2"])
        self.assertFalse(summary["primary"]["sample_win"])
        self.assertEqual(summary["comparisons"], 12)
        self.assertLess(summary["sessions"]["four"]["calls"], 9)

    def test_missing_and_duplicate(self):
        self.simulate()
        p = self.out / "four.jsonl"
        txt = p.read_bytes()
        for changed in (txt + txt, txt.split(b"\n", 1)[1], txt.replace(b'"cap": 96', b'"cap": 6')):
            p.write_bytes(changed)
            with self.assertRaises(ValueError):
                stats.report(self.out)

    def test_reject_remapped_text(self):
        self.simulate()
        p = self.out / "blind.json"
        data = runner.read(p)
        data[0]["options"]["x1a"] = "other"
        p.write_text(runner.json.dumps(data), encoding="utf8")
        with self.assertRaises(ValueError):
            stats.report(self.out)
