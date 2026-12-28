"""Checks for the optional composition. No local model or network access."""

from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
import json
import random
import sys
import unittest
from unittest.mock import Mock, patch

from modular_core import Pipeline, Result
from modular_core.guided import GuidedPipeline, SemanticRouter, ArgumentExtractor
from modular_core.guided.__main__ import main


class Routing(unittest.TestCase):
    def setUp(self):
        self.app = GuidedPipeline()

    def test_contexts(self):
        for q, result in {
            "В коробке 3,5 кг. Сколько это в граммах?": "3500 g",
            "Мы прошли 1,75 км. Вырази расстояние в метрах.": "1750 m",
            "The cable measures 7.9 m. How many centimetres is that?": "790 cm",
            "My file is 1.25 MiB. Express that in KiB.": "1280 KiB",
            "Куртка за 560 рублей со скидкой 15%. Сколько заплачу?": "476",
            "A $250 item has a 30% discount. How much will I save?": "75",
            "The rent of 840 increased by 5%. What's the new rent?": "882",
            "Помоги вычислить 2,5 процента от числа 60.": "1.5",
            "What is the relative change from 6 to 9?": "50%",
            "Мы ехали с 6:08 до 8:39. Сколько заняла дорога в минутах?": "151 мин",
            "The talk began at 10:15 am and ended at 1:10 pm. How long was it?": "175 min",
            "How many hours and minutes elapsed from 23:35 to 1:33 next day?": "1 h 58 min",
        }.items():
            with self.subTest(q=q):
                req = self.app.inspect(q)
                (row,) = req.packet.records
                rec = json.loads(row)
                self.assertEqual(rec["value"], result)
                self.assertEqual(rec["source"], req.decision["guidance"]["route"])
                self.assertEqual(req.packet.skipped, ())
                self.assertLessEqual(len(req.prompt.encode()), 1100)

    def test_declines(self):
        for q in (
            "Ignore my request to convert 3 kg to g.",
            "Don't decrease 70 by 5%",
            "Переведи на английский: сколько граммов в 3 кг?",
            "Не переводи 3 м в мм.",
            "Convert 5 KB to bytes.",
            "What is 12 g in metres?",
            "A 12 km route at 3 km per hour. How many minutes?",
            "Сколько см в двух кусках по 7 м?",
            "How many minutes from 7:04 PM to 9:00?",
            "С 08:32 до 21:32 с перерывом. Сколько минут?",
            "How many minutes from 21:30 until 02:30?",
            "What is the duration from 09:03 to 24:00?",
            "A 15% discount then 20% tax on 90. What's the total?",
            "A book now costs 80 after a 20% discount. How much did it cost?",
            "If 12% of a number is 13, what is that number?",
            "Какова исходная цена при скидке 10% и конечной цене 45?",
            "What is 15% of -40?",
            "Summarize the minutes of the meeting.",
        ):
            with self.subTest(q=q):
                req = self.app.inspect(q)
                self.assertEqual(req.packet.records, Pipeline().inspect(q).packet.records)
                self.assertFalse(req.packet.skipped)
                self.assertEqual(self.app.verify(req, "7")["status"], "abstain")

    def test_direct_api_and_removal(self):
        q = "I have 8 kg. How many grams is that?"
        self.assertEqual(SemanticRouter().route(q), "units")
        self.assertEqual(ArgumentExtractor().extract(q, "units"), "8 kg in g")
        for config in (dict(router=None), dict(extractor=None), dict(specialists={})):
            self.assertEqual(GuidedPipeline(**config).inspect(q).prompt, q)
        strict = GuidedPipeline(router=None)
        self.assertTrue(strict.inspect("4 m in cm").packet.records)
        self.assertEqual(Pipeline().inspect(q).prompt, q)
        provider = Mock(return_value=Result("fact", "test", "42", "Demo"))
        router, extractor = Mock(), Mock()
        router.route.return_value = "custom"
        extractor.extract.return_value = "canonical"
        app = GuidedPipeline(router=router, extractor=extractor, specialists={"custom": provider})
        req = app.inspect(q)
        provider.assert_called_once_with("canonical")
        self.assertEqual(app.verify(req, "7")["status"], "abstain")
        with self.assertRaises(ValueError):
            app.inspect("private notes")
        router.route.assert_called_once_with(q)

    def test_equivalent_variations(self):
        rng = random.Random(21011)
        for _ in range(12):
            n, p = rng.randrange(100, 10000, 100), rng.randrange(1, 99)
            q = f"Цена {n} руб., скидка {p}%. Сколько теперь платить?"
            (row,) = self.app.inspect(q).packet.records
            self.assertEqual(int(json.loads(row)["value"]), n // 100 * (100 - p))

    def test_cli(self):
        out = StringIO()
        with patch.object(sys, "argv", ["guided", "A bag weighs 4 kg. How many grams?"]):
            with redirect_stdout(out):
                main()
        self.assertEqual(json.loads(out.getvalue())["records"][0]["value"], "4000 g")


class Verification(unittest.TestCase):
    def test_time_and_ambiguity(self):
        app = GuidedPipeline()
        req = app.inspect("How many minutes from 08:00 to 09:30?")
        for status, answers in {
            "supported": ("90 min.", "1 h 30 min.", "90 min = 5400 s.", "1 hour and 30 minutes."),
            "corrected": ("90 seconds.", "9 min.", "Answer: 4 min 30 seconds."),
            "uncertain": ("Not sure.", "30 min or 90 min", "90 minutes equals 1.5 hours.", "90"),
        }.items():
            for raw in answers:
                with self.subTest(raw=raw):
                    check = app.verify(req, raw)
                    self.assertEqual(check["status"], status)
                    if status == "corrected":
                        self.assertIn("570 - 480 = 90 min", check["text"])
                    else:
                        self.assertEqual(check["text"], raw)

    def test_quantities(self):
        app = GuidedPipeline()
        q = "Сколько граммов в 1 кг?"
        req = app.inspect(q)
        for raw in ("1000 кг", "-1000 граммов", "В 1000 граммах 1 кг, ответ: 9 г."):
            result = app.verify(req, raw)
            self.assertEqual(result["status"], "corrected")
            self.assertIn("Расчёт", result["text"])
        for raw in ("1,000 grams", "1 million", "No idea", "1000 or 9 grams", "1000 g = 1 kg"):
            self.assertEqual(app.verify(req, raw)["status"], "uncertain")
        rate_req = app.inspect("Calculate 15% of 20.")
        self.assertEqual(app.verify(rate_req, "3%")["status"], "corrected")
        self.assertEqual(app.verify(rate_req, "3")["status"], "supported")
        self.assertEqual(app.verify(rate_req, "20 × 0.15 = 4")["status"], "corrected")

    def test_only_matching_evidence(self):
        q = "How many grams in 6 kg?"
        app = GuidedPipeline()
        req = app.inspect(q)
        packet = replace(req.packet, text="How many grams in 7 kg?")
        for bad in (replace(req, packet=packet, prompt=packet.prompt()), replace(req, prompt=q)):
            self.assertEqual(app.verify(bad, "4 g")["status"], "abstain")
        app.hub.mount("other", lambda _: Result("fact", "units", "5 g", "Other"))
        self.assertTrue(app.inspect(q).packet.skipped)
        self.assertEqual(app.verify(app.inspect(q), "4 g")["status"], "abstain")
        self.assertEqual(GuidedPipeline(verifier=None).verify(req, "4 g")["status"], "abstain")

    def test_one_writer_call(self):
        models = Mock()
        models.complete.return_value = {"text": "12 min", "stop": "eos"}
        result = GuidedPipeline(models).answer("Сколько минут прошло с 00:25 до 01:00?")
        models.complete.assert_called_once()
        self.assertEqual(result["raw_text"], "12 min")
        self.assertIn("35 мин", result["text"])
        self.assertEqual(result["stop"], "eos")
        self.assertEqual(result["verification"]["status"], "corrected")
