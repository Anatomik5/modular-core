import json
import unittest
from examples.sensors import grayscale, contact
from modular_core import Pipeline, Result, Hub, Space, Vector
from modular_core.experts.finger import State, step
from modular_core.routing.select import prepare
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
