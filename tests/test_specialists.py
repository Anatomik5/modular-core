"""Independent unit and integration checks. No local writer is needed."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import sys
import unittest
from unittest.mock import patch

from modular_core import Hub, Pipeline, Result
from modular_core.__main__ import main
from modular_core.experts import intervals, percentages, units
from modular_core.experts.specialists import install


class CalculationTests(unittest.TestCase):
    def check_cases(self, provider, cases):
        for prompt, expected in cases.items():
            with self.subTest(prompt=prompt):
                result = provider(prompt)
                self.assertIsInstance(result, Result)
                self.assertEqual(result.kind, "calculation")
                self.assertEqual(result.value, expected)
                self.assertTrue(result.basis.endswith("= " + expected))
                self.assertEqual(provider(prompt), result)

    def test_units(self):
        self.check_cases(
            units.solve,
            {
                "Переведите 4,32 километра в метры.": "4320 m",
                "How many millimetres are there in 1.25 cm?": "12.5 mm",
                "Convert 0.08kg to mg": "80000 mg",
                "Сколько секунд в 1,1 часах?": "3960 s",
                "1 min in hours": "1/60 h",
                "Convert 1 B to GiB": "0.000000000931322574615478515625 GiB",
                "0,5 МиБ в КиБ": "512 KiB",
                "How many bytes in 0 KiB?": "0 B",
            },
        )

    def test_percentages(self):
        self.check_cases(
            percentages.solve,
            {
                "Сколько будет 2,5% от 30?": "0.75",
                "What is 150 percent of 7.2?": "10.8",
                "Increase 125 by 12%": "140",
                "Уменьши число 75 на 8 процентов.": "69",
                "20 после увеличения на 15%": "23",
                "Decrease 91 by 100%": "0",
                "Процентное изменение с 12 до 9?": "-25%",
                "What is the percentage change from 6 to 7?": "50/3%",
            },
        )

    def test_intervals(self):
        self.check_cases(
            intervals.solve,
            {
                "Сколько минут прошло с 08:44 до 09:03?": "19 мин",
                "How many minutes are there between 00:00 and 23:59?": "1439 min",
                "Сколько часов и минут между 23:12 и 01:18 следующего дня?": "2 ч 6 мин",
                "From 23:59 to 00:00 overnight in minutes": "1 min",
                "From 10:15 to 13:15 in hours and minutes": "3 h 0 min",
            },
        )

    def test_decline_without_fallback(self):
        hub = Hub()
        install(hub)
        for prompt in (
            "1 km to kg",
            "1 Мг в г",
            "2 Мм в м",
            "2 Kib to B",
            "1,000kg to t",
            "Не переводи 2 см в мм",
            "1 kg 25 g in mg",
            "3 km in m and cm",
            "1 GB in B",
            "Percentage change from 0 to 5",
            "Увеличь 1 на 10% и еще на 15%",
            "Don't decrease 70 by 5%",
            "25% от 40 плюс 5",
            "25% от -10",
            "From 14:00 to 14:00",
            "From 20:00 to 02:00",
            "From 20:00 to 22:00 overnight",
            "Between 00:60 and 11:00",
            "С 05:00 до 24:00",
            "С 12:01 до 12:45 без перерыва",
            "From 10:00 to 13:00 in seconds",
            "From 10:00 to 12:00 and 13:00 to 14:00",
        ):
            with self.subTest(prompt=prompt):
                packet = hub.prepare(prompt)
                self.assertEqual((packet.records, packet.skipped), ((), ()))


class RegistrationTests(unittest.TestCase):
    def test_pipeline_opt_in_and_removal(self):
        app = Pipeline()
        prompt = "3 h in seconds"
        baseline = app.inspect(prompt)
        self.assertEqual(app.hub.names, ())
        install(app.hub)
        self.assertEqual(app.hub.names, ("units", "percentages", "intervals"))
        for name, q in (
            ("units", prompt),
            ("percentages", "12% of 25"),
            ("intervals", "From 14:51 to 16:01 in minutes"),
        ):
            request = app.inspect(q)
            self.assertEqual(request.packet.skipped, ())
            (row,) = request.packet.records
            self.assertEqual(json.loads(row)["source"], name)
            self.assertIn(row, request.prompt)
        app.hub.remove("units")
        self.assertEqual(app.inspect(prompt), baseline)
        self.assertEqual(Pipeline().inspect(prompt), baseline)

    def test_duplicate_registration_is_atomic(self):
        hub = Hub()
        hub.mount("intervals", lambda q: None)
        with self.assertRaises(ValueError):
            install(hub)
        self.assertEqual(hub.names, ("intervals",))

    def test_cli_modes(self):
        def inspect(*flags):
            output = StringIO()
            with patch.object(sys, "argv", ["modular_core", "5 kg in g", *flags]):
                with redirect_stdout(output), redirect_stderr(StringIO()):
                    main()
            return json.loads(output.getvalue())

        self.assertEqual(inspect()["records"], [])
        self.assertEqual(inspect("--plain")["records"], [])
        self.assertEqual(inspect("--specialists")["records"][0]["value"], "5000 g")
        with self.assertRaises(SystemExit) as rejected:
            inspect("--specialists", "--plain")
        self.assertEqual(rejected.exception.code, 2)
