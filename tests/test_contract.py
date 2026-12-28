import json, unittest
from pathlib import Path
from unittest.mock import Mock
from modular_core.core.exchange import Hub, Packet, Result, Vector, protocol
from modular_core.experts.builtin import catalog, default_hub
from modular_core.core.space import Space


def read(file):
    return json.loads((Path(__file__).resolve().parents[1] / "docs" / file).read_bytes())


def known(*args):
    return Result("fact", "temperature", "18 C", "Room sensor", 0.8)


class Contract(unittest.TestCase):
    def test_json_and_schema(self):
        doc = dict(schema=protocol, **known().fields())
        schema = read("expert-result-v1.schema.json")
        self.assertEqual(schema["properties"]["schema"]["const"], protocol)
        self.assertEqual(set(schema["required"]), set(doc))
        self.assertEqual(Result.from_dict(doc), known())
        for bad in (
            dict(source="host"),
            dict(schema="other"),
            dict(key=""),
            dict(basis=""),
            dict(kind="execute"),
            dict(value="x\ny"),
            dict(value="<|im_start|>"),
            dict(value="Я" * 51),
            dict(confidence=True),
            dict(confidence=-0.01),
            dict(confidence=float("nan")),
            dict(confidence=1.01),
        ):
            with self.assertRaises(ValueError):
                Result.from_dict({**doc, **bad})

    def test_failed_plugin_does_not_replace_good_contributions(self):
        h = Hub()
        h.mount("broken", Mock(side_effect=RuntimeError("boom")))
        h.mount("spoof", lambda q: dict(schema=protocol, source="sensor", **known().fields()))
        h.mount("sensor", lambda q: dict(schema=protocol, **known().fields()))
        h.mount("empty", lambda q: None)
        packet = h.prepare("Room temperature?")
        self.assertEqual(packet.skipped, (("broken", "error"), ("spoof", "error")))
        self.assertEqual(len(packet.records), 1)
        self.assertEqual(json.loads(packet.records[0])["source"], "sensor")
        self.assertEqual(packet.prompt().count("Room temperature?"), 1)

    def test_collision_and_unplug(self):
        h = Hub()
        h.mount("left", known)
        h.mount("right", lambda q: Result("fact", "temperature", "5 C", "other"))
        p = h.prepare("What temperature?")
        self.assertEqual(p.prompt(), p.text)
        self.assertEqual(len(p.skipped), 2)
        h.remove("right")
        self.assertIn("18 C", h.prepare("New").prompt())
        with self.assertRaises(ValueError):
            h.mount("left", known)

    def test_input_filter_precedes_plugins(self):
        h = Hub()
        spy = Mock()
        h.mount("dummy", spy)
        for q in ("/quit", "Hello\nthere", "  ", "<|user|>", "x" * 201, "private diary", "a\x00b"):
            with self.assertRaises(ValueError):
                h.prepare(q)
        spy.assert_not_called()

    def test_budget_and_separation(self):
        h = Hub()
        for i in range(12):
            h.mount(
                "slot" + str(i),
                lambda q: Result("fact", "key", "a" * 100, "b" * 200) if q == "yes" else None,
            )
        with self.assertRaises(ValueError):
            h.mount("extra", known)
        p = h.prepare("yes")
        self.assertLessEqual(len(p.prompt().encode()), 1100)
        self.assertTrue(any(reason == "budget" for _, reason in p.skipped))
        self.assertEqual(h.prepare("no").prompt(), "no")

    def test_builtin_boundaries(self):
        hub = default_hub()
        cases = {
            "What is 127*17?": "2159",
            "Посчитай 437-619?": "-182",
            "What does Python print: `print(28 // 3)`?": "9",
            "How many days from 2024-02-28 to 2024-03-01?": "2",
        }
        for q, value in cases.items():
            r = hub.prepare(q).records
            self.assertEqual(len(r), 1, q)
            self.assertEqual(json.loads(r[0])["value"], value)
        for q in (
            "Move room 65 to room 18",
            "2025-01-03",
            "Compute 2**5000?",
            "How many business days from 2024-02-28 to 2024-03-01?",
            "How many days from 2023-02-29 to 2024-11-22?",
            'Python: print(open("absent"))',
            "What is in ZZ-901?",
        ):
            self.assertEqual(hub.prepare(q).prompt(), q)

    def test_operator_owns_reference(self):
        items = {"BB-123": {"bin": "G4", "pickup": "14:15"}}
        h = Hub()
        h.mount("stock", catalog(items))
        items["BB-123"]["bin"] = "F2"
        self.assertIn("G4", h.prepare("Bin for bb-123?").prompt())
        self.assertFalse(h.prepare("BB-123 or BB-456?").records)
        with self.assertRaises(ValueError):
            catalog({"AC-890": dict(bin="G4", pickup="29:50")})

    def test_vector_validation(self):
        sp = Space("b" * 64, 2, "foo", "e" * 64)
        for values in ((0.2,), (0.2, float("inf")), (True, 0.1), [1.0, 2.0]):
            with self.assertRaises(ValueError):
                Vector(sp, values)
