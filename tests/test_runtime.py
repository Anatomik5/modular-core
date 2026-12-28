"""Exercise scheduling, configuration and failures without launching an inference engine."""

import io
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from modular_core.runtime import LocalModels, gguf, limits


def response(model, reason="stop", tokens=2):
    return {
        "model": model,
        "choices": [{"message": {"content": " ok "}, "finish_reason": reason}],
        "usage": {"completion_tokens": tokens},
    }


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.config = Path(__file__).resolve().parents[1] / "examples" / "models.example.toml"
        self.pool = LocalModels.from_toml(self.config)

    def test_example_is_relative_to_file_and_lazy(self):
        expected = (self.config.parent / "weights" / "writer.gguf").resolve()
        self.assertEqual(self.pool._models["writer"], expected)
        with self.assertRaises(RuntimeError):
            self.pool.complete("writer", "context", "hello")

    def test_invalid_config(self):
        for table in ("", "[models]", "[models]\nx = 5", "[models]\nx = '//remote/share'"):
            with (
                self.subTest(table=table),
                patch.object(
                    Path,
                    "open",
                    return_value=io.BytesIO(('server = "server.exe"\n' + table).encode()),
                ),
                self.assertRaises(ValueError),
            ):
                LocalModels.from_toml(self.config)

    def test_slot_is_exclusive_and_reusable(self):
        other = LocalModels.from_toml(self.config)
        with self.pool:
            with self.assertRaises(RuntimeError), other:
                self.fail("Second pool entered")
        with other:
            self.assertTrue(other._active)

    @patch.object(gguf, "_port", return_value=30001)
    @patch.object(gguf, "_launch")
    def test_reuse_and_switch(self, launch, _port):
        events = []

        def start(server, model, *args):
            events.append("start " + model.stem)
            process = Mock()
            process.wait.side_effect = lambda **kw: events.append("stop " + model.stem)
            return process

        def answer(payload=None):
            name = self.pool._identifier
            if payload is None:
                return {"data": [{"id": name}]}
            self.assertEqual(payload["model"], name)
            self.assertEqual(payload["temperature"], 0)
            self.assertFalse(payload["cache_prompt"])
            return response(name)

        launch.side_effect = start
        with self.pool, patch.object(self.pool, "_request", side_effect=answer):
            for alias in ("planner", "planner", "writer"):
                result = self.pool.complete(alias, "system", "question")
                self.assertEqual(result, {"text": "ok", "tokens": 2, "stop": "eos"})
        self.assertEqual(events, ["start planner", "stop planner", "start writer", "stop writer"])

    @patch.object(gguf, "_port", return_value=30001)
    @patch.object(gguf, "_launch")
    def test_failed_probe_closes_child(self, launch, _port):
        with self.pool, patch.object(self.pool, "_request", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.pool.complete("planner", "system", "prompt")
            launch.return_value.stdin.close.assert_called_once()
            launch.return_value.wait.assert_called_once()
            self.assertIsNone(self.pool._credential)

    @patch.object(gguf, "_launch")
    def test_bad_input_starts_nothing(self, launch):
        with self.pool:
            for args in (
                ("unknown", "system", "prompt", 1),
                ("planner", "system", "prompt", 129),
                ("planner", "system", "prompt", True),
                ("planner", "system", "<|start", 1),
            ):
                with self.assertRaises(ValueError):
                    self.pool.complete(*args)
        launch.assert_not_called()

    def test_completion_boundary(self):
        self.assertEqual(gguf._reply(response("a", "length"), "a", 2)["stop"], "limit")
        for invalid in (response("b"), response("a", "other"), response("a", tokens=3)):
            with self.assertRaises(ValueError):
                gguf._reply(invalid, "a", 2)

    def test_windows_job_limits(self):
        with patch.object(limits.c, "WinDLL", create=True) as library:
            kernel = library.return_value
            limits._constrain()
        first, second = kernel.SetInformationJobObject.call_args_list
        self.assertEqual((first.args[1], second.args[1]), (9, 15))
        bounds, rate = first.args[2]._obj, second.args[2]._obj
        self.assertEqual(bounds.job, 512 * 1024**2)
        self.assertEqual(bounds.basic.flags, 0x200 | 0x2000)
        self.assertEqual((rate.flags, rate.rate), (5, 5000))
        kernel.AssignProcessToJobObject.assert_called_once()

    def test_memory_reserves_weights_separately(self):
        def available(pointer):
            pointer._obj[2] = 513 * 1024**2
            return True

        with patch.object(limits.c, "windll", create=True) as library:
            library.kernel32.GlobalMemoryStatusEx.side_effect = available
            limits.check_memory(1024**2)
            with self.assertRaises(MemoryError):
                limits.check_memory(1024**2 + 1)
