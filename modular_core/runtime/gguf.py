"""One on-demand llama-server per interpreter. No remote backends or downloads."""

from contextlib import closing
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
import tomllib

from . import limits

_HOST = "127.0.0.1"
_SLOT = threading.Lock()
_RESPONSE_LIMIT = 256 * 1024
_SETTINGS = {
    "context": (64, 131072),
    "threads": (1, 256),
    "max_tokens": (1, 32768),
    "prompt_bytes": (1, 1024**2),
    "timeout": (1, 3600),
    "workspace_mib": (128, 65536),
}


def _number(name, value, low, high, *types):
    if type(value) not in (types or (int,)) or not low <= value <= high:
        raise ValueError(f"Expected {name} from {low} to {high}")
    return value


def _path(base, name):
    if type(name) is not str or not name.strip() or name.startswith(("\\\\", "//")):
        raise ValueError("Expected a local file path")
    return (base / name).resolve()


def _port():
    with socket.socket() as sock:
        sock.bind((_HOST, 0))
        return sock.getsockname()[1]


def _environment(server, credential, gpu=False):
    windows = os.name == "nt"
    keep = ("SYSTEMROOT", "WINDIR", "TEMP", "TMP") if windows else ("HOME", "TMPDIR")
    env = {key: os.environ[key] for key in keep if key in os.environ}
    system = [str(Path(env["SYSTEMROOT"]) / "System32")] if windows else ["/usr/bin", "/bin"]
    env.update(
        PATH=os.pathsep.join([str(server.parent), *system]),
        LLAMA_ARG_REPACK="0",
        LLAMA_API_KEY=credential,
    )
    if not gpu:
        env["CUDA_VISIBLE_DEVICES"] = "-1"
    return env


def _launch(server, model, port, identifier, credential, context, threads, workspace, gpu=False):
    windows = os.name == "nt"
    runnable = server.suffix.lower() == ".exe" if windows else os.access(server, os.X_OK)
    if not server.is_file() or not runnable:
        raise ValueError("Expected a local llama-server executable")
    with model.open("rb") as file:
        if file.read(4) != b"GGUF":
            raise ValueError("Missing GGUF file signature")
        size = os.fstat(file.fileno()).st_size
        # On a graphics card the weights leave main memory and the buffers mostly do.
        limits.check_memory(0 if gpu else size, min(workspace, 1024**3) if gpu else workspace)

    # llama.cpp puts as many layers as fit on the card and keeps the rest on the processor.
    # Small batches save memory on a processor but would slow a card down.
    place = (
        ["--fit", "on"]
        if gpu
        else "--device none -ngl 0 --no-op-offload --fit off -b 64 -ub 16".split()
    )
    args = [
        sys.executable,
        "-I",
        "-S",
        "-B",
        str(Path(limits.__file__).resolve()),
        # The driver counts video memory towards the process, so a cap would stop the model.
        "0" if gpu else str(workspace),
        str(server),
        "-m",
        str(model),
        "--alias",
        identifier,
        "--host",
        _HOST,
        "--port",
        str(port),
        "--offline",
        *place,
        "-t",
        str(threads),
        "-tb",
        str(threads),
        "-np",
        "1",
        "-c",
        str(context),
        "--no-cache-prompt",
        "--cache-ram",
        "0",
        "--no-webui",
        "--jinja",  # The model's own template switches its thinking mode per request.
        "--ctx-checkpoints",
        "0",
        "--threads-http",
        "2",
        "-fa",
        "on",
        "--no-warmup",
    ]
    # Either way a console Ctrl+C reaches only the host, which then stops the server.
    detached = {"start_new_session": True}
    if windows:
        detached = {"creationflags": subprocess.CREATE_NO_WINDOW}
    return subprocess.Popen(
        args,
        env=_environment(server, credential, gpu),
        cwd=server.parent,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **detached,
    )


def _kill(process):
    if os.name == "nt":
        process.kill()
    else:
        os.killpg(process.pid, signal.SIGKILL)  # The launcher leads its own group.


def _reply(data, identifier, max_tokens):
    if data.get("model") != identifier or len(data.get("choices", ())) != 1:
        raise ValueError("Unexpected model or reply count")
    choice = data["choices"][0]
    text = choice["message"]["content"]
    reason = choice["finish_reason"]
    tokens = data["usage"]["completion_tokens"]
    if (
        type(text) is not str
        or type(tokens) is not int
        or not 0 <= tokens <= max_tokens
        or reason not in ("stop", "length")
    ):
        raise ValueError("Invalid completion")
    return {
        "text": text.strip(),
        "tokens": tokens,
        "stop": "limit" if reason == "length" else "eos",
    }


class LocalModels:
    """Use as a context manager. Switching aliases stops the previous server first."""

    def __init__(
        self,
        server,
        models,
        *,
        context=8192,
        threads=3,
        max_tokens=6144,
        prompt_bytes=24576,
        timeout=3600,
        workspace_mib=2048,
        gpu=False,
    ):
        self._server = server
        self._models = dict(models)
        self._context = _number("context", context, *_SETTINGS["context"])
        self._threads = _number("threads", threads, *_SETTINGS["threads"])
        self._max_tokens = _number("max_tokens", max_tokens, *_SETTINGS["max_tokens"])
        self._prompt_bytes = _number("prompt_bytes", prompt_bytes, *_SETTINGS["prompt_bytes"])
        self._timeout = _number("timeout", timeout, *_SETTINGS["timeout"], int, float)
        self._workspace = 1024**2 * _number(
            "workspace_mib", workspace_mib, *_SETTINGS["workspace_mib"]
        )
        if type(gpu) is not bool:
            raise ValueError("Expected gpu to be true or false")
        self._gpu = gpu
        if max_tokens >= context:
            raise ValueError("Expected max_tokens below context")
        self._lock = threading.RLock()
        self._active = False
        self._process = self._alias = self._credential = None

    @classmethod
    def from_toml(cls, path):
        path = Path(path).resolve()
        with path.open("rb") as file:
            config = tomllib.load(file)
        settings = config.pop("settings", {})
        config.pop("council", None)  # Read by modular_core.team.
        if set(config) != {"server", "models"} or not isinstance(config["models"], dict):
            raise ValueError("Specify server and a [models] table")
        if not isinstance(settings, dict) or not set(settings) <= {*_SETTINGS, "gpu"}:
            raise ValueError("Unknown entry in [settings]")
        models = config["models"]
        if not models or any(
            not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", k) for k in models
        ):
            raise ValueError("Expected one or more short model aliases")
        return cls(
            _path(path.parent, config["server"]),
            {k: _path(path.parent, v) for k, v in models.items()},
            **settings,
        )

    def check(self, alias):
        """Load one model and let it say a word. Return seconds, raise if something is wrong."""
        path = self._models[alias]
        if not self._server.is_file():
            raise ValueError(f"No such file: {self._server}")
        if not path.is_file():
            raise ValueError(f"No such file: {path}")
        if self._gpu and not self._cards():
            raise ValueError("This llama-server build sees no graphics card. A CUDA build is needed")
        started = time.monotonic()
        self.complete(alias, "Reply with one word.", "Say: ready", 8)
        return time.monotonic() - started

    def _cards(self):
        """Names of the graphics cards that the server can use."""
        done = subprocess.run(
            [str(self._server), "--list-devices"],
            env=_environment(self._server, "none", True),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=60,
        )
        return re.findall(r"^\s+((?:CUDA|Vulkan|ROCm|SYCL|MTL|Metal)\d*): ", done.stdout, re.M)

    @property
    def aliases(self):
        return list(self._models)

    def identity(self, alias):
        """Change whenever a recorded reply of this alias may no longer be reproducible."""
        path = self._models[alias]
        stat = path.stat()
        return [str(path), stat.st_size, stat.st_mtime_ns, self._context] + ["gpu"] * self._gpu

    def cancel(self):
        """Abort the request running in another thread. It raises there."""
        if (process := self._process) is not None and process.poll() is None:
            _kill(process)

    def __enter__(self):
        with self._lock:
            if not _SLOT.acquire(blocking=False):
                raise RuntimeError("Local model slot is occupied")
            self._active = True
            return self

    def __exit__(self, *args):
        with self._lock:
            if self._active:
                self._stop()
                self._active = False
                _SLOT.release()

    def _stop(self):
        if self._process is not None:
            self._process.stdin.close()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                _kill(self._process)
                self._process.wait(timeout=5)
        self._process = self._alias = self._credential = None

    def _request(self, payload=None, timeout=None):
        if self._process.poll() is not None:
            raise RuntimeError("Local server exited. Check build options, memory and weights.")
        probe = payload is None
        limit = max(_RESPONSE_LIMIT, 64 * self._max_tokens)
        with closing(HTTPConnection(_HOST, self._port, timeout=1 if probe else timeout)) as conn:
            conn.request(
                "GET" if probe else "POST",
                "/v1/models" if probe else "/v1/chat/completions",
                None if probe else json.dumps(payload).encode(),
                {"Authorization": "Bearer " + self._credential, "Content-Type": "application/json"},
            )
            response = conn.getresponse()
            raw = response.read(limit + 1)
            if probe and response.status == 503:
                return {}
            if response.status != 200 or len(raw) > limit or self._process.poll() is not None:
                raise RuntimeError(f"Invalid local response (HTTP {response.status})")
        return json.loads(raw)

    def _start(self, alias, deadline):
        self._port = _port()
        self._credential = secrets.token_hex(32)
        self._identifier = secrets.token_hex(16)
        self._process = _launch(
            self._server,
            self._models[alias],
            self._port,
            self._identifier,
            self._credential,
            self._context,
            self._threads,
            self._workspace,
            self._gpu,
        )
        # A longer request timeout also allows a slower load, up to five minutes.
        deadline = min(deadline, time.monotonic() + min(300, max(45, self._timeout / 2)))
        while time.monotonic() < deadline:
            try:
                models = self._request().get("data", [])
                if any(entry["id"] == self._identifier for entry in models):
                    self._alias = alias
                    return
            except (OSError, HTTPException):
                pass
            time.sleep(0.15)
        raise TimeoutError("Timed out waiting for local model")

    def complete(
        self,
        alias,
        system,
        prompt,
        max_tokens=1024,
        *,
        temperature=0,
        seed=36,
        thinking=False,
        timeout=None,
    ):
        """Return text, tokens and stop. `timeout` covers loading and generation together."""
        if type(alias) is not str or alias not in self._models:
            raise ValueError("Unknown model alias")
        if type(max_tokens) is not int or not 1 <= max_tokens <= self._max_tokens:
            raise ValueError(f"Expected 1 to {self._max_tokens} output tokens")
        _number("temperature", temperature, 0, 2, int, float)
        _number("seed", seed, 0, 2**32 - 2)  # llama.cpp reads 2**32 - 1 as a random seed.
        if type(thinking) is not bool:
            raise ValueError("Expected thinking to be True or False")
        for value in (system, prompt):
            if (
                type(value) is not str
                or not value.strip()
                or "<|" in value
                or len(value.encode()) > self._prompt_bytes
            ):
                raise ValueError(f"Expected plain text within {self._prompt_bytes} UTF-8 bytes")
        limit = self._timeout if timeout is None else min(self._timeout, timeout)
        deadline = time.monotonic() + limit
        with self._lock:
            if not self._active:
                raise RuntimeError("Open LocalModels with a context manager")
            try:
                if self._alias != alias:
                    self._stop()
                    self._start(alias, deadline)
                if (left := deadline - time.monotonic()) <= 0:
                    raise TimeoutError("No time left for the reply")
                data = self._request(
                    {
                        "model": self._identifier,
                        "stream": False,
                        "n": 1,
                        "temperature": temperature,
                        "seed": seed,
                        "max_tokens": max_tokens,
                        "cache_prompt": False,
                        "chat_template_kwargs": {"enable_thinking": thinking},
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": prompt},
                        ],
                    },
                    left,
                )
                return _reply(data, self._identifier, max_tokens)
            except HTTPException as exc:
                self._stop()
                raise RuntimeError("Local server closed the connection") from exc
            except BaseException:
                self._stop()
                raise
