"""Synthetic pipeline and masking checks for trial 02. No model calls."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from . import scale, scale_report
from .evaluate import write_new


class ScaleChecks(unittest.TestCase):
    def test_incremental(self):
        for n, q in enumerate(
            [
                "Convert 51 cm to mm.",
                "What is 15% of 80?",
                "How many minutes between 05:31 and 07:16?",
            ]
        ):
            paths = [scale.prepare(q, p) for p in scale.PROFILES]
            self.assertTrue(all(r.prompt == q for r in paths[: n + 2]))
            self.assertTrue(all(r.prompt != q for r in paths[n + 2 :]))
            calls = scale.plan(q, 0, 0)
            self.assertEqual(len(calls), 2)
            self.assertEqual({p for _, m in calls for p in m}, set(scale.PROFILES))
        self.assertEqual(len(scale.plan("Why does the sky look blue?", 1, 2)), 1)

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            records = []
            scale.verify()
            rows = scale.read_cases()
            for block, (size, half) in enumerate(scale.ORDER):
                write_new(
                    out / f"session{block}.json",
                    dict(
                        block=block,
                        model=size,
                        samples=2,
                        cold_ms=500,
                        rss_bytes=4 * scale.MIB,
                        server_peak_bytes=3 * scale.MIB,
                    ),
                )
                for i, case in enumerate(rows[half * 15 : half * 15 + 15]):
                    for prompt, profiles in scale.plan(case["question"], i, block):
                        records.append(
                            dict(
                                block=block,
                                model=size,
                                id=case["id"],
                                profiles=profiles,
                                prompt=prompt,
                                text="constant",
                                stop="eos",
                                tokens=1,
                                generation_ms=25,
                            )
                        )

            def save(rows):
                (out / "generations.jsonl").write_text(
                    "".join(json.dumps(row) + "\n" for row in rows), encoding="utf8"
                )

            save(records)
            scale_report.blind(out)
            batch = scale_report.read(out / "blind.json")
            self.assertEqual(len(batch), 30)
            self.assertTrue(all(len(r["options"]) == 1 for r in batch))
            write_new(out / "grades.json", {next(iter(r["options"])): 1 for r in batch})
            result = scale_report.stats(out)
            self.assertEqual(result["generations"], len(records))
            self.assertEqual(result["scores"]["four_full"]["full"], 30)
            self.assertEqual(result["effects"]["eight"]["ties"], 30)
            self.assertFalse(result["effects"]["four"]["positive"])
            for bad in ["prompt", "model", "block", "id", "stop", "profiles"]:
                damaged = deepcopy(records)
                damaged[0][bad] = {} if bad == "profiles" else "wrong"
                save(damaged)
                with self.assertRaises(ValueError):
                    scale_report.matched(out)
            save(records[:-1])
            with self.assertRaises(ValueError):
                scale_report.matched(out)
