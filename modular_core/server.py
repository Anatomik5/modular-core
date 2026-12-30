"""Serve the team as one model through the common chat-completions protocol, locally only."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import queue
import threading
import time
from urllib.parse import urlsplit
import uuid

from .assistant import _russian, describe, render
from .session import Cancelled

NAME = "modular-core"
_BODY_LIMIT = 1024**2
_HISTORY_BYTES = 6000
_LOCAL = ("127.0.0.1", "localhost", "::1")


def _content(message):
    content = message.get("content")
    if isinstance(content, list):
        if any(not isinstance(p, dict) or p.get("type") != "text" for p in content):
            raise ValueError("Only text messages are supported")
        content = "\n".join(p.get("text", "") for p in content)
    if not isinstance(content, str):
        raise ValueError("Expected text in every message")
    return content.strip()


def split(messages):
    """Return (question, context). The oldest turns go first when the history is long."""
    if not isinstance(messages, list) or not all(isinstance(m, dict) for m in messages):
        raise ValueError("Expected a list of messages")
    if not messages or messages[-1].get("role") != "user":
        raise ValueError("Expected the last message to come from the user")
    question = _content(messages[-1])
    if not question:
        raise ValueError("Expected a question")
    rules, turns = [], []
    for message in messages[:-1]:
        text = _content(message)
        if not text:
            continue
        if message.get("role") in ("system", "developer"):
            rules.append(text)
        else:
            who = "User" if message.get("role") == "user" else "Assistant"
            turns.append(f"{who}: {text}")
    while turns and len("\n".join(turns).encode()) > _HISTORY_BYTES:
        turns.pop(0)
    parts = []
    if rules:
        parts.append("Instructions:\n" + "\n".join(rules))
    if turns:
        parts.append("Earlier conversation:\n" + "\n".join(turns))
    if parts:
        parts.append("Current request:")
    return question, "\n\n".join(parts)


class _Handler(BaseHTTPRequestHandler):
    server_version = NAME
    sys_version = ""

    def log_message(self, *args):  # Questions and addresses stay out of the terminal.
        pass

    def _allowed(self):
        """Refuse web pages from other sites, including ones that rebind a DNS name."""
        host = urlsplit("//" + self.headers.get("Host", "")).hostname
        origin = self.headers.get("Origin")
        if host in _LOCAL and (origin is None or urlsplit(origin).hostname in _LOCAL):
            return True
        self._json(403, dict(error=dict(message="Only local clients are allowed")))
        return False

    def _headers(self, status, kind, length=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        if length is not None:
            self.send_header("Content-Length", str(length))
        if status != 403 and (origin := self.headers.get("Origin")):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Vary", "Origin")
        self.end_headers()

    def _json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self._headers(status, "application/json; charset=utf-8", len(body))
        self.wfile.write(body)

    def do_OPTIONS(self):
        if self._allowed():
            self._headers(204, "text/plain", 0)

    def do_GET(self):
        if not self._allowed():
            return
        if self.path.rstrip("/") == "/v1/models":
            entry = dict(id=NAME, object="model", created=0, owned_by="local")
            return self._json(200, dict(object="list", data=[entry]))
        self._json(404, dict(error=dict(message="Not found")))

    def do_POST(self):
        if not self._allowed():
            return
        if self.path.rstrip("/") != "/v1/chat/completions":
            return self._json(404, dict(error=dict(message="Not found")))
        try:
            length = int(self.headers.get("Content-Length", ""))
            if not 0 < length <= _BODY_LIMIT:
                raise ValueError("Expected a body of at most 1 MiB")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("Expected a JSON object")
            question, context = split(body.get("messages"))
        except (ValueError, RecursionError) as exc:
            return self._json(400, dict(error=dict(message=str(exc))))
        self._answer(question, context, bool(body.get("stream")))

    def _answer(self, question, context, stream):
        russian = _russian(question)
        events = queue.Queue()
        session = None

        def work():
            nonlocal session
            try:
                with self.server.turn:  # One question at a time: one set of weights fits.
                    session = self.server.active = self.server.assistant.session()
                    if stopped.is_set():
                        return
                    result = self.server.assistant.answer(
                        question,
                        context=context,
                        session=session,
                        on_event=lambda **e: events.put(("progress", describe(e, russian))),
                    )
                events.put(("final", render(result, russian)))
            except Cancelled:
                pass
            except Exception as exc:  # The client needs an answer whatever went wrong.
                events.put(("error", str(exc) or type(exc).__name__))

        stopped = threading.Event()
        threading.Thread(target=work, daemon=True).start()
        base = dict(id="chatcmpl-" + uuid.uuid4().hex, created=int(time.time()), model=NAME)
        if not stream:
            while (event := events.get())[0] == "progress":
                pass
            if event[0] == "error":
                return self._json(500, dict(error=dict(message=event[1])))
            message = dict(role="assistant", content=event[1])
            choice = dict(index=0, message=message, finish_reason="stop")
            return self._json(200, dict(base, object="chat.completion", choices=[choice]))

        def send(delta, finish=None):
            choice = dict(index=0, delta=delta, finish_reason=finish)
            chunk = dict(base, object="chat.completion.chunk", choices=[choice])
            write(f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n")

        def write(text):
            self.wfile.write(text.encode())
            self.wfile.flush()

        try:
            self._headers(200, "text/event-stream; charset=utf-8")
            send(dict(role="assistant", content=""))
            while True:
                try:
                    kind, text = events.get(timeout=self.server.heartbeat)
                except queue.Empty:
                    write(": still working\n\n")
                    continue
                if kind == "progress":  # Shown by chat programs as the model's thinking.
                    send(dict(reasoning_content=text + "\n"))
                    continue
                send(dict(content=text))
                send({}, "stop")
                return write("data: [DONE]\n\n")
        except OSError:  # The client left. Do not keep the processor busy for nobody.
            stopped.set()
            if session is not None:
                session.cancel()


def make(assistant, port, *, heartbeat=10):
    server = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    server.daemon_threads = True
    server.assistant, server.heartbeat, server.turn = assistant, heartbeat, threading.Lock()
    server.active = None
    return server
