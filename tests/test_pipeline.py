import json
import unittest
from unittest.mock import patch
from examples.sensors import grayscale, contact
from modular_core import Pipeline, Result, Hub, Space, Vector
from modular_core.experts.finger import State, step
from modular_core.routing.select import prepare
from modular_core.routing.plans import GUIDE
from modular_core.core.exchange import digest


class Pool:
    def __init__(self, operation="46-13"):
        self.operation = operation
        self.calls = []

    def complete(self, alias, system, prompt, max_tokens):
        self.calls.append((alias, prompt))
        if alias == "small":
            if isinstance(self.operation, Exception):
                raise self.operation
            return {"text": self.operation, "stop": "eos"}
        return {"text": "done", "stop": "eos"}


class Integration(unittest.TestCase):
    def test_no_model_for_inspection(self):
        app = Pipeline()
        self.assertEqual(
            json.loads(app.inspect("Calculate 42*11.").packet.records[0])["value"], "462"
        )
        with self.assertRaises(RuntimeError):
            app.answer("Calculate 42*11.")

    def test_switch_writer_and_decline_unrelated(self):
        pool = Pool()
        app = Pipeline(pool, planner="small")
        for writer in ["first", "second"]:
            app.answer("Why is snow white?", writer)
        self.assertEqual(pool.calls, [(w, "Why is snow white?") for w in ["first", "second"]])

    def test_optional_planner(self):
        q = "A shelf held 46 boxes. We removed 13. How many are left?"
        for plan in ["46-13", "46+13", RuntimeError("busy")]:
            pool = Pool(plan)
            Pipeline(pool, planner="small").answer(q)
            self.assertEqual([c[0] for c in pool.calls], ["small", "writer"])
            self.assertEqual('"value":"33"' in pool.calls[-1][1], plan == "46-13")
            if plan != "46-13":
                self.assertEqual(pool.calls[-1][1], q)
        for key, bad in [("stop", "limit"), ("question", digest("other")), ("engine", "lists")]:
            proposal = dict(text="46-13", engine="arithmetic", question=digest(q), stop="eos")
            proposal[key] = bad
            self.assertEqual(prepare(q, proposal)[0], q)

    def test_sensors_and_detach(self):
        app = Pipeline()
        state, sensor = contact(State(), -0.6, 1, 0.4)
        app.hub.mount("finger", sensor)
        app.hub.mount("frame", grayscale(bytes([0, 255])))
        packet = app.inspect("Observations?").packet
        values = {json.loads(x)["key"]: json.loads(x)["value"] for x in packet.records}
        self.assertEqual(values["image.mean"], "0.500")
        self.assertLess(state.t, 0)
        self.assertIn("delta_t=-", values["finger.contact"])
        _, signals = step(state, None, 1)
        self.assertIsNone(signals["pain"])
        self.assertIsNone(signals["unpleasantness"])
        app.hub.remove("finger")
        self.assertNotIn("finger", app.inspect("Observations?").prompt)
        self.assertEqual(len(packet.records), 2)

    def test_conflict_with_tool(self):
        app = Pipeline()
        app.hub.mount("other", lambda _: Result("fact", "answer", "200", "Alternative"))
        request = app.inspect("What is 17 * 23?")
        self.assertEqual(request.prompt, request.packet.text)
        self.assertEqual(len(request.packet.skipped), 2)

    def test_instruction_cost_follows_delivered_calculation(self):
        space = Space("b" * 64, 2, "demo", "a" * 64)
        vector = Vector(space, (0.25, 0.75))
        for text, conflict, accepted in [
            ("Describe the observations.", False, False),
            ("Sum [8, 7] twice.", False, False),
            ("What is 17 * 23?", True, False),
            ("What is 17 * 23?", False, True),
        ]:
            with self.subTest(text=text, conflict=conflict):
                app = Pipeline()
                calls = []

                def observe(q, i):
                    calls.append(i)
                    return Result("observation", f"sensor{i}", "v" * 88, "я" * 68, vector=vector)

                if conflict:
                    app.hub.mount("other", lambda _: Result("fact", "answer", "200", "Other"))
                for i in range(3):
                    app.hub.mount(f"s{i}", lambda q, i=i: observe(q, i))
                with patch.object(app, "_calculate", wraps=app._calculate) as calculate:
                    request = app.inspect(text)
                calculate.assert_called_once_with(text)
                self.assertEqual(calls, [0, 1, 2])
                packet = request.packet
                sources = [json.loads(row)["source"] for row in packet.records]
                expected = ["tools", "s0", "s1"] if accepted else ["s0", "s1", "s2"]
                self.assertEqual(sources, expected)
                self.assertEqual(
                    packet.vectors([space]), {n: vector for n in expected if n != "tools"}
                )
                self.assertEqual(request.prompt, packet.prompt() + (GUIDE if accepted else ""))
                self.assertLessEqual(len(request.prompt.encode()), 1100)

    def test_per_source_costs_add_to_reserve_only_on_delivery(self):
        hub = Hub()
        hub.mount("one", lambda _: Result("fact", "a", "A", "данные"))
        hub.mount("two", lambda _: Result("fact", "b", "B", "данные"))
        text = "Данные?"
        full = hub.prepare(text)
        free = 1100 - len(full.prompt().encode())
        costs = {"one": 10, "two": free - 17}
        self.assertEqual(hub.prepare(text, reserve=7, source_costs=costs), full)
        smaller = hub.prepare(text, reserve=8, source_costs=costs)
        self.assertEqual(smaller.skipped, (("two", "budget"),))
        later = hub.prepare(text, source_costs={"one": 1100})
        self.assertEqual(later.records, full.records[1:])
        for invalid in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                hub.prepare(text, source_costs={"two": invalid})

    def test_bound_vectors(self):
        app = Pipeline(tools=False)
        space = Space("b" * 64, 2, "demo", "a" * 64)
        data = Vector(space, (0.5, 0.8))
        app.hub.mount(
            "sample", lambda _: Result("observation", "sample", "ok", "frame", vector=data)
        )
        packet = app.inspect("Describe").packet
        self.assertEqual(packet.vectors([]), {})
        self.assertEqual(packet.vectors([space]), {"sample": data})
        self.assertNotIn("0.8", packet.prompt())

    def test_profile_limits(self):
        app = Pipeline()
        for n in range(11):
            app.hub.mount("m" + str(n), lambda _: Result("fact", "item", "a" * 100, "b" * 200))
        req = app.inspect("Calculate 9*7")
        self.assertLessEqual(len(req.prompt.encode()), 1100)
        self.assertTrue(req.packet.skipped)
        other = Hub()
        other.mount("m0", lambda _: None)
        with self.assertRaises(ValueError):
            other.extend(app.hub)
        self.assertEqual(other.names, ("m0",))

    def test_disable_all(self):
        app = Pipeline(tools=False)
        self.assertEqual(app.inspect("Calculate 17*23.").prompt, "Calculate 17*23.")
