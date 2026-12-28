"""Exercise the measurement and grading code on synthetic replies, without any weights."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .evaluate import ARMS, mask, paired, replies, summary, write_new
from .trial import ORDER, MIB, build, inputs, measure


class Echo:
    def complete(self, alias, system, prompt, max_tokens):
        return dict(text=alias if "Tool records" in prompt else "base", stop="eos", tokens=1)


class Guards(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        rows = inputs()
        self.data = []
        for block, (alias, half) in enumerate(ORDER):
            write_new(
                self.root / f"block{block}.json",
                dict(
                    block=block,
                    alias=alias,
                    samples=2,
                    cold_ms=100 + block,
                    rss_bytes=MIB * (3 if alias == "four" else 5),
                    server_peak_bytes=MIB * (2 if alias == "four" else 4),
                    modular_first_cold=bool(block % 2),
                ),
            )
            for k, item in enumerate(rows[half * 12 : half * 12 + 12]):
                modes = [False, True]
                if (alias == "eight") ^ bool(k % 2) ^ bool(half):
                    modes.reverse()
                for flag in modes:
                    result = measure(Echo(), alias, item["question"], flag)
                    row = dict(
                        id=item["id"],
                        block=block,
                        arm=alias + ("_plus" if flag else "_plain"),
                        **result,
                    )
                    row["ms"] = 1 + k + half * 12
                    self.data.append(row)
        self.save()

    def save(self):
        (self.root / "answers.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in self.data), encoding="utf8"
        )

    def test_symmetric_and_separate(self):
        for item in inputs():
            q = item["question"]
            self.assertEqual(build(None, False, q).inspect(q).prompt, q)
            req = build(None, True, q).inspect(q)
            if item["group"] == "dual":
                self.assertEqual(
                    [json.loads(s)["source"] for s in req.packet.records], ["image", "touch"]
                )
            self.assertFalse(req.packet.skipped)

    def test_grading(self):
        mask(self.root)
        blind = json.loads((self.root / "blind.json").read_bytes())
        self.assertEqual(len(blind), 24)
        grades = {}
        for row in blind:
            self.assertEqual(set(row), {"id", "question", "options", "rubric"})
            self.assertEqual(len(row["options"]), len(set(row["options"].values())))
            for key, text in row["options"].items():
                grades[key] = int(text != "eight")
        write_new(self.root / "grades.json", grades)
        result = summary(self.root)
        self.assertEqual(result["arms"]["four_plus"]["full"], 24)
        for arm in ARMS:
            obs = result["arms"][arm]
            self.assertEqual(obs["median_ms"], 12.5)
            self.assertEqual(obs["p95_ms"], 23)
        self.assertEqual(
            result["arms"]["eight_plus"]["full"], 24 - result["arms"]["eight_plus"]["changed"]
        )
        self.assertEqual(result["arms"]["eight_plus"]["cold_ms"], 103)
        self.assertEqual(result["arms"]["four_plus"]["cold_ms"], 101)
        self.assertTrue(result["replicate"])
        self.assertEqual(paired(0, 0), 1)
        self.assertEqual(paired(8, 1), 0.0390625)
        self.assertEqual(paired(3, 2), paired(2, 3))

    def test_incomplete_and_changed(self):
        last = self.data.pop()
        self.save()
        with self.assertRaises(ValueError):
            replies(self.root)
        self.data.append(last)
        for key, bad in [("arm", "invalid"), ("prompt", "leak"), ("stop", "error"), ("tokens", 97)]:
            old = last[key]
            last[key] = bad
            self.save()
            with self.assertRaises(ValueError):
                replies(self.root)
            last[key] = old
