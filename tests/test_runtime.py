"""Exercise scheduling, configuration and failures without launching an inference engine."""

import io
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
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
        expected = (self.config.parent / "weights" / "qwen3.5-4b.gguf").resolve()
        self.assertEqual(self.pool._models["first"], expected)
        with self.assertRaises(RuntimeError):
            self.pool.complete("first", "context", "hello")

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

        def answer(payload=None, timeout=None):
            name = self.pool._identifier
            if payload is None:
                return {"data": [{"id": name}]}
            self.assertEqual(payload["model"], name)
            self.assertEqual(payload["temperature"], 0)
            self.assertFalse(payload["cache_prompt"])
            return response(name)

        launch.side_effect = start
        with self.pool, patch.object(self.pool, "_request", side_effect=answer):
            for alias in ("second", "second", "first"):
                result = self.pool.complete(alias, "system", "question")
                self.assertEqual(result, {"text": "ok", "tokens": 2, "stop": "eos"})
        self.assertEqual(
            events, ["start gemma3-4b", "stop gemma3-4b", "start qwen3.5-4b", "stop qwen3.5-4b"]
        )

    @patch.object(gguf, "_port", return_value=30001)
    @patch.object(gguf, "_launch")
    def test_failed_probe_closes_child(self, launch, _port):
        with self.pool, patch.object(self.pool, "_request", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.pool.complete("second", "system", "prompt")
            launch.return_value.stdin.close.assert_called_once()
            launch.return_value.wait.assert_called_once()
            self.assertIsNone(self.pool._credential)

    @patch.object(gguf, "_launch")
    def test_bad_input_starts_nothing(self, launch):
        with self.pool:
            for args in (
                ("unknown", "system", "prompt", 1),
                ("second", "system", "prompt", 6145),
                ("second", "system", "prompt", True),
                ("second", "system", "<|start", 1),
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
            limits._constrain(512 * 1024**2)
        first, second = kernel.SetInformationJobObject.call_args_list
        self.assertEqual((first.args[1], second.args[1]), (9, 15))
        bounds, rate = first.args[2]._obj, second.args[2]._obj
        self.assertEqual(bounds.job, 512 * 1024**2)
        self.assertEqual(bounds.basic.flags, 0x200 | 0x2000)
        self.assertEqual((rate.flags, rate.rate), (5, 5000))
        kernel.AssignProcessToJobObject.assert_called_once()
        with patch.object(limits.c, "WinDLL", create=True) as library:
            limits._constrain(0)
        bounds = library.return_value.SetInformationJobObject.call_args_list[0].args[2]._obj
        self.assertEqual(bounds.basic.flags, 0x2000)

    def test_graphics_card(self):
        with tempfile.TemporaryDirectory() as folder:
            server, model = Path(folder, "llama-server.exe"), Path(folder, "a.gguf")
            server.touch(mode=0o755)
            model.write_bytes(b"GGUF" + bytes(96))
            seen = {}
            for gpu in (False, True):
                with (
                    patch.object(gguf.limits, "check_memory") as memory,
                    patch.object(gguf.subprocess, "Popen") as popen,
                ):
                    gguf._launch(server, model, 1, "id", "key", 8192, 3, 2**20, gpu)
                seen[gpu] = popen.call_args.args[0]
                self.assertEqual(memory.call_args.args, (0 if gpu else 100, 2**20))
                self.assertEqual("CUDA_VISIBLE_DEVICES" in popen.call_args.kwargs["env"], not gpu)
            self.assertIn("none", seen[False])
            self.assertNotIn("none", seen[True])
            self.assertEqual(seen[True][5], "0")  # No memory cap.

            pool = LocalModels(server, {"a": model}, gpu=True)
            listing = "Available devices:\n  {}\n"
            for line, cards in (("(none)", []), ("CUDA0: RTX 3060 (6143 MiB, 5000 MiB free)", ["CUDA0"])):
                with patch.object(gguf.subprocess, "run") as run:
                    run.return_value.stdout = listing.format(line)
                    self.assertEqual(pool._cards(), cards)
                    if not cards:
                        with self.assertRaisesRegex(ValueError, "no graphics card"):
                            pool.check("a")
        self.assertNotEqual(pool._gpu, LocalModels(server, {})._gpu)
        with self.assertRaises(ValueError):
            LocalModels(server, {}, gpu=1)

    def test_memory_reserves_weights_separately(self):
        def available(pointer):
            pointer._obj[2] = 513 * 1024**2
            return True

        with (
            patch.object(limits.os, "name", "nt"),
            patch.object(limits.c, "windll", create=True) as library,
        ):
            library.kernel32.GlobalMemoryStatusEx.side_effect = available
            limits.check_memory(1024**2, 512 * 1024**2)
            with self.assertRaises(MemoryError):
                limits.check_memory(1024**2 + 1, 512 * 1024**2, patience=0)

    def test_posix_memory_sources(self):
        meminfo = io.StringIO("MemTotal: 9 kB\nMemAvailable:    1024 kB\n")
        with patch("builtins.open", return_value=meminfo):
            self.assertEqual(limits._available_posix(), 1024**2)

        values = {"SC_PHYS_PAGES": 10, "SC_PAGE_SIZE": 4096}

        def sysconf(name):
            if name not in values:
                raise ValueError("unrecognized configuration name")
            return values[name]

        with (
            patch("builtins.open", side_effect=FileNotFoundError),
            patch.object(limits.os, "sysconf", side_effect=sysconf, create=True),
        ):
            self.assertEqual(limits._available_posix(), 40960)
            values["SC_AVPHYS_PAGES"] = 3
            self.assertEqual(limits._available_posix(), 12288)
            values.clear()
            with self.assertRaises(OSError):
                limits._available_posix()

    def test_settings_validation(self):
        for good in ({}, {"context": 4096, "max_tokens": 1024, "timeout": 2.5}):
            LocalModels("server", {}, **good)
        for bad in (
            {"context": 63},
            {"context": True},
            {"context": 6144},  # Not above the default max_tokens.
            {"threads": 0},
            {"threads": 2.0},
            {"max_tokens": "64"},
            {"max_tokens": 8192},
            {"prompt_bytes": 0},
            {"timeout": 0},
            {"timeout": float("nan")},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                LocalModels("server", {}, **bad)

    def test_settings_table(self):
        def load(tail):
            text = "server = 'server'\n[models]\nx = 'x.gguf'\n" + tail
            with patch.object(Path, "open", return_value=io.BytesIO(text.encode())):
                return LocalModels.from_toml(self.config)

        pool = load("[settings]\ncontext = 7000\nthreads = 2\ntimeout = 120.5\n")
        self.assertEqual((pool._context, pool._threads, pool._timeout), (7000, 2, 120.5))
        self.assertEqual((pool._max_tokens, pool._prompt_bytes), (6144, 24576))
        for tail in (
            "[settings]\nctx = 2048",
            "[settings]\ncontext = '2048'",
            "[[settings]]\ncontext = 2048",
            "[other]\ncontext = 2048",
        ):
            with self.subTest(tail=tail), self.assertRaises(ValueError):
                load(tail)

    @patch.object(gguf, "_port", return_value=30001)
    @patch.object(gguf, "_launch")
    def test_settings_and_sampling_reach_the_server(self, launch, _port):
        payloads = []

        def answer(payload=None, timeout=None):
            if payload is None:
                return {"data": [{"id": pool._identifier}]}
            payloads.append(payload)
            return response(pool._identifier)

        settings = {"context": 1024, "threads": 2, "max_tokens": 200, "prompt_bytes": 5000}
        settings["workspace_mib"] = 300
        pool = LocalModels("server", {"a": "a.gguf"}, **settings)
        with pool, patch.object(pool, "_request", side_effect=answer):
            pool.complete("a", "system", "question", 150)
            pool.complete("a", "system", "x" * 5000, 200, temperature=0.7, seed=1, thinking=True)
            for bad in (
                {"max_tokens": 201},
                {"prompt": "x" * 5001},
                {"temperature": -1},
                {"temperature": True},
                {"temperature": float("nan")},
                {"temperature": 10**400},
                {"thinking": 1},
                {"seed": 1.0},
                {"seed": -1},
                {"seed": 2**32 - 1},
            ):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    pool.complete(
                        **{"alias": "a", "system": "s", "prompt": "p", "max_tokens": 9, **bad}
                    )
        self.assertEqual(launch.call_args.args[-4:], (1024, 2, 300 * 1024**2, False))
        first, second = payloads
        self.assertEqual(
            {k: v for k, v in first.items() if k not in ("model", "messages")},
            {
                "stream": False,
                "n": 1,
                "temperature": 0,
                "seed": 36,
                "max_tokens": 150,
                "cache_prompt": False,
                "chat_template_kwargs": {"enable_thinking": False},
            },
        )
        self.assertEqual((second["temperature"], second["seed"]), (0.7, 1))
        self.assertTrue(second["chat_template_kwargs"]["enable_thinking"])

    def test_windows_launch(self):
        with tempfile.TemporaryDirectory() as folder:
            server, model = Path(folder, "server.exe"), Path(folder, "a.gguf")
            other = Path(folder, "server")
            for path in (server, other):
                path.touch()
            model.write_bytes(b"GGUF")
            with (
                patch.dict(os.environ, {"SYSTEMROOT": "root", "SECRET": "x"}),
                patch.object(gguf.limits, "check_memory"),
                patch.object(gguf.subprocess, "CREATE_NO_WINDOW", 7, create=True),
                patch.object(gguf.subprocess, "Popen") as popen,
                patch.object(gguf, "Path", type(server)),
                patch.object(gguf.os, "name", "nt"),
            ):
                gguf._launch(server, model, 1, "id", "key", 8192, 3, 2**20)
                with self.assertRaises(ValueError):
                    gguf._launch(other, model, 1, "id", "key", 8192, 3, 2**20)
        args, options = popen.call_args.args[0], popen.call_args.kwargs
        for flag, value in (("-t", "3"), ("-tb", "3"), ("-c", "8192")):
            self.assertEqual(args[args.index(flag) + 1], value)
        self.assertEqual(options["creationflags"], 7)
        self.assertNotIn("start_new_session", options)
        self.assertNotIn("SECRET", options["env"])
        self.assertIn("System32", options["env"]["PATH"])


@unittest.skipIf(os.name == "nt", "POSIX process handling")
class PosixLaunchTests(unittest.TestCase):
    """A stand-in server records its PID and environment, then sleeps."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        self.server, self.model = self.folder / "llama-server", self.folder / "a.gguf"
        self.server.write_text(
            f"#!{sys.executable} -ISB\n"
            "import json, os, time\n"
            "with open('state.tmp', 'w') as file:\n"
            "    json.dump([os.getpid(), os.getppid(), dict(os.environ)], file)\n"
            "os.rename('state.tmp', 'state')\n"
            "time.sleep(60)\n"
        )
        self.server.chmod(0o700)
        self.model.write_bytes(b"GGUF")

    def wait(self, ready):
        deadline = time.monotonic() + 10
        while not (value := ready()):
            self.assertLess(time.monotonic(), deadline, "Timed out")
            time.sleep(0.02)
        return value

    def started(self):
        state = self.folder / "state"
        self.wait(state.exists)
        return gguf.json.loads(state.read_text())

    def gone(self, pid):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        # An orphan stays a zombie where init is slow to reap it.
        stat = Path(f"/proc/{pid}/stat")
        try:
            return stat.read_text().rpartition(")")[2].split()[0] == "Z"
        except OSError:
            return not stat.exists() and Path("/proc/self").exists()

    def launch(self):
        process = gguf._launch(self.server, self.model, 1, "id", "key", 8192, 3, 2**20)
        self.addCleanup(process.stdin.close)
        self.addCleanup(process.wait, 10)
        return process

    def test_rejects_non_executable_and_non_gguf(self):
        self.model.write_bytes(b"oops")
        with self.assertRaises(ValueError):
            self.launch()
        self.model.write_bytes(b"GGUF")
        self.server.chmod(0o600)
        if not os.access(self.server, os.X_OK):
            with self.assertRaises(ValueError):
                self.launch()

    def test_environment_and_normal_stop(self):
        with patch.dict(os.environ, {"SECRET": "x", "LD_LIBRARY_PATH": "/elsewhere"}):
            process = self.launch()
        pid, parent, env = self.started()
        self.assertEqual(parent, process.pid)
        self.assertNotIn("SECRET", env)
        self.assertEqual(env["LLAMA_API_KEY"], "key")
        name = "DYLD_LIBRARY_PATH" if sys.platform == "darwin" else "LD_LIBRARY_PATH"
        self.assertEqual(env[name], str(self.folder))
        process.stdin.close()
        process.wait(5)
        self.assertTrue(self.gone(pid))

    def test_forced_stop_takes_the_whole_group(self):
        process = self.launch()
        pid = self.started()[0]
        gguf._kill(process)
        process.wait(5)
        self.wait(lambda: self.gone(pid))

    @unittest.skipUnless(sys.platform == "linux", "Needs PR_SET_PDEATHSIG")
    def test_killed_launcher_takes_the_server(self):
        process = self.launch()
        pid = self.started()[0]
        process.kill()
        self.wait(lambda: self.gone(pid))

    def test_killed_host_takes_the_server(self):
        # The second host forks a process that keeps the pipe open past the crash.
        for fork in ("", "os.fork() or (time.sleep(5), os._exit(0));"):
            with self.subTest(fork=bool(fork)):
                code = (
                    "import os, sys, time; from pathlib import Path;"
                    "from modular_core.runtime import gguf;"
                    "p = gguf._launch(Path(sys.argv[1]), Path(sys.argv[2]), 1, 'id', 'key', 8192, 3, 2**20);"
                    f"{fork} time.sleep(60)"
                )
                host = subprocess.Popen(
                    [sys.executable, "-c", code, str(self.server), str(self.model)],
                    cwd=Path(__file__).resolve().parents[1],
                )
                try:
                    pid, launcher, _ = self.started()
                finally:
                    host.send_signal(signal.SIGKILL)
                    host.wait(5)
                self.wait(lambda: self.gone(pid) and self.gone(launcher))
                (self.folder / "state").unlink()
