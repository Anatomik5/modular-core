"""Checks for the two-stage recording and replay, using synthetic answers."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import guidance as run
from . import guidance_report as report
from .evaluate import write_new

ROWS = [
    {"id": "x01", "group": "units", "lang": "en", "question": "Convert 7 kg to grams."},
    {"id": "x02", "group": "general", "lang": "ru", "question": "Что такое звук?"},
]


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.enterContext(patch.object(report, "cases", return_value=ROWS))
        self.enterContext(patch.object(report, "check"))
        self.enterContext(patch.object(report, "STUDY", self.out))
        write_new(self.out / "rubrics.json", {"x01": "7000 g", "x02": "wave"})
        seen = set()
        for stage, models in run.STAGES.items():
            with (self.out / f"{stage}.jsonl").open("x", encoding="utf8") as f:
                for model in models:
                    calls = 0
                    for i, r in enumerate(ROWS):
                        for mode, app, req, ms in run.plans(r["question"], stage, i, model):
                            row = dict(
                                id=r["id"], model=model, mode=mode, prep_ms=ms, **run.context(req)
                            )
                            raw = "4 g" if i == 0 else "wave"
                            key = (model, r["id"], req.prompt)
                            if key not in seen:
                                seen.add(key)
                                row["reply"] = dict(ms=5, stop="eos", text=raw, tokens=2)
                                calls += 1
                            if app:
                                row.update(review=app.verify(req, raw), review_ms=0.01)
                            f.write(json.dumps(row) + "\n")
                    write_new(
                        self.out / f"{stage}_{model}.json",
                        dict(calls=calls, samples=3, rss=123, server=12, cold_ms=80),
                    )

    def test_replay(self):
        report.mask(self.out)
        blind = run.read(self.out / "blind.json")
        grades = {c: int(text != "4 g") for r in blind for c, text in r["options"].items()}
        write_new(self.out / "reviews.json", dict(first=grades, second=grades, adjudication={}))
        data = report.report(self.out)
        self.assertEqual(data["comparisons"], 16)
        self.assertEqual(data["calls"], 6)
        self.assertEqual(data["primary"]["wins"], ["x01"])
        self.assertEqual(data["effects"]["four"]["verification"]["wins"], ["x01"])
        self.assertEqual(data["primary"]["p"], 1)
        self.assertEqual(data["unique"], 3)
        blind[0]["question"] = "Unrelated"
        (self.out / "blind.json").write_text(json.dumps(blind), encoding="utf8")
        with self.assertRaises(ValueError):
            report.report(self.out)

    def test_postprocessing_and_order(self):
        path = self.out / "guided.jsonl"
        rows = list(run.stream(self.out, "guided"))
        for kind in ("edit", "reorder", "drop", "duplicate"):
            records = json.loads(json.dumps(rows))
            if kind == "edit":
                records[0]["review"]["text"] = "Invented"
            elif kind == "reorder":
                records.reverse()
            elif kind == "drop":
                records.pop()
            else:
                records.append(records[-1])
            path.write_text("\n".join(map(json.dumps, records)), encoding="utf8")
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                report.replay(self.out)

    def test_review(self):
        batch = [dict(options={"x01a": "example"})]
        data = dict(first={"x01a": 1}, second={"x01a": 0}, adjudication={})
        with self.assertRaises(ValueError):
            report.resolve(batch, data)
        data["adjudication"]["x01a"] = [0, "incorrect"]
        self.assertEqual(report.resolve(batch, data), ({"x01a": 0}, 0))
        data["second"]["x01a"] = True
        with self.assertRaises(ValueError):
            report.resolve(batch, data)
