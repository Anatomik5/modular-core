"""Team settings, sessions, sorting, writing and the local server. No model is needed."""

from contextlib import redirect_stderr, redirect_stdout
from http.client import HTTPConnection
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from modular_core.__main__ import check
from modular_core import Assistant, Step, load_team
from modular_core.assistant import SORT, describe, render
from modular_core.server import make, split
from modular_core.session import Cancelled, Journal, Session
from modular_core.team import Team
from modular_core.council.sandbox import failures
from modular_core.writing import DRAFT, EXAMPLES, REVIEW, REVISE, compose


class Pool:
    """Answers by system text. Records calls."""

    def __init__(self, replies):
        self.replies, self.calls, self.cancelled = replies, [], threading.Event()

    def identity(self, alias):
        return [alias]

    def cancel(self):
        self.cancelled.set()

    def complete(self, alias, system, prompt, max_tokens, **options):
        self.calls.append((alias, system, prompt, options))
        reply = self.replies[system] if system in self.replies else self.replies["other"]
        if isinstance(reply, Exception):
            raise reply
        if callable(reply):
            reply = reply()
        return {"text": reply, "tokens": 1, "stop": "eos"}


def team(**changes):
    plan = (Step("a", "reason"), Step("a", "reason", seed=1))
    return Team(**{"plan": plan, "writer": "a", "sorter": "a", **changes})


class TeamSettings(unittest.TestCase):
    def load(self, tail, models="a = 'a.gguf'\nb = 'b.gguf'\nc = 'c.gguf'"):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "models.toml")
            path.write_text(f"server = 's'\n[models]\n{models}\n{tail}", "utf-8")
            return load_team(path)

    def test_defaults_use_two_models(self):
        plan = self.load("").plan
        self.assertEqual([s.alias for s in plan], ["a", "a", "a", "b", "b"])
        self.assertEqual({s.alias for s in self.load("", "x = 'x'").plan}, {"x"})

    def test_three_models_and_routes(self):
        members = self.load(
            "[council]\nstages = [['c:code', 'a:reason'], ['b:think']]\nminutes = 1.5\n"
            "journal = 'j.jsonl'\nreviewer = 'b'\n[council.routes]\nfact = [['a:reason']]\n"
        )
        self.assertEqual(members.plan_for("code"), members.plan)
        self.assertEqual([(s.alias, s.stage) for s in members.plan], [("c", 0), ("a", 0), ("b", 1)])
        self.assertEqual(members.plan_for("fact"), (Step("a", "reason"),))
        self.assertEqual(len(members.plan_for(None, think=False)), 2)
        self.assertEqual((members.reviewer, members.journal.name), ("b", "j.jsonl"))

    def test_mistakes_are_named(self):
        for tail in (
            "stages = [['x:code']]",
            "stages = [['a:guess']]",
            "stages = ['a:code']",
            "stages = []",
            "quorum = 0",
            "minutes = -1",
            "reviewer = 'x'",
            "typo = 1",
            "journal = ''",
            "routes = {text = [['a:code']]}",
            "minutes = nan",
        ):
            with self.subTest(tail=tail), self.assertRaises(ValueError):
                self.load("[council]\n" + tail)

    def test_example(self):
        path = Path(__file__).resolve().parents[1] / "examples" / "models.example.toml"
        self.assertEqual(load_team(path).plan, self.load("", "first = 'a'\nsecond = 'b'").plan)


class Sessions(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name, "sub", "journal.jsonl")

    def test_finished_replies_survive_a_restart(self):
        pool = Pool({"other": "ANSWER: 5"})
        for _ in range(2):
            session = Session(pool, journal=Journal(self.path))
            session.complete("a", "s", "secret question", 9, seed=1)
        self.assertEqual(len(pool.calls), 1)
        session.complete("a", "s", "secret question", 9, seed=2)
        self.assertEqual(len(pool.calls), 2)
        self.assertNotIn("secret", self.path.read_text("utf-8"))

    def test_torn_line_loses_only_itself(self):
        Journal(self.path).put("k", {"text": "1"})
        with self.path.open("a") as file:
            file.write('{"key": "x", "re')
        journal = Journal(self.path)
        journal.put("y", {"text": "2"})
        again = Journal(self.path)
        self.assertEqual((again.get("k"), again.get("y")), ({"text": "1"}, {"text": "2"}))
        self.assertIsNone(again.get("x"))

    def test_budget_and_cancellation(self):
        pool = Pool({"other": "x"})
        session = Session(pool, minutes=1)
        session.complete("a", "s", "q", 9)
        self.assertLessEqual(pool.calls[0][3]["timeout"], 60)
        session._deadline = time.monotonic() - 1
        with self.assertRaises(TimeoutError):
            session.complete("a", "s", "q", 9)
        session.cancel()
        self.assertTrue(pool.cancelled.is_set())
        with self.assertRaises(Cancelled):
            session.complete("a", "s", "q", 9)

    def test_spent_budget_keeps_earlier_votes(self):
        assistant = Assistant(Pool({"other": "ANSWER: 5"}), team())
        session = assistant.session()
        original, replies = session.complete, []

        def complete(*args, **options):
            if replies:
                raise TimeoutError
            replies.append(1)
            return original(*args, **options)

        session.complete = complete
        result = assistant.answer("q", kind="logic", session=session)
        self.assertEqual((result["answer"], result["agreed"]), ("5", False))


class Answers(unittest.TestCase):
    def test_sorting_separates_long_answers(self):
        for reply, kind in (("**Text**", "text"), ("program", "program"), ("value", None), ("5", None), (OSError(), None)):
            with self.subTest(reply=reply):
                pool = Pool({SORT: reply, DRAFT: "a poem", "other": "ANSWER: 5"})
                self.assertEqual(Assistant(pool, team()).answer("q")["kind"], kind)

    def test_coder_writes_programs_only(self):
        for reply, alias in (("program", "b"), ("text", "a")):
            with self.subTest(reply=reply):
                pool = Pool({SORT: reply, DRAFT: "x"})
                Assistant(pool, team(coder="b")).answer("q")
                self.assertEqual([c[0] for c in pool.calls], ["a", alias])

    def test_writer_replaces_a_coder_that_cannot_start(self):
        replies = [MemoryError("too big"), "x"]

        def draft():
            if isinstance(reply := replies.pop(0), Exception):
                raise reply
            return reply

        pool = Pool({SORT: "program", DRAFT: draft})
        self.assertEqual(Assistant(pool, team(coder="b")).answer("q")["answer"], "x")
        self.assertEqual([c[0] for c in pool.calls], ["a", "b", "a"])

    def test_named_kind_uses_its_route(self):
        pool = Pool({"other": "Because.\n\nANSWER: 5"})
        members = team(routes={"fact": (Step("b", "reason"),)}, quorum=1)
        result = Assistant(pool, members).answer("q", kind="fact")
        self.assertEqual([c[0] for c in pool.calls], ["b"])
        self.assertEqual((result["kind"], result["explanation"]), ("fact", "Because."))
        self.assertEqual(render(result, False), "Because.\n\n**Answer: 5**")

    def test_unclear_kind_uses_the_general_plan(self):
        pool = Pool({SORT: "I think so", "other": "ANSWER: 5"})
        result = Assistant(pool, team()).answer("q")
        self.assertEqual((result["kind"], result["agreed"]), (None, True))

    def test_calculator_needs_no_model_even_in_a_conversation(self):
        pool = Pool({})
        result = Assistant(pool, team()).answer("5 kg in g", context="Earlier: hi")
        self.assertEqual((result["answer"], pool.calls), ("5000 g", []))

    def test_unconfirmed_answer_says_so(self):
        result = dict(kind="logic", answer="5", agreed=False, explanation="")
        self.assertIn("стоит проверить", render(result, True))
        self.assertIn("не удалось", render(dict(result, answer=None), True))

    def test_failed_examples_are_shown(self):
        result = dict(kind="text", answer="def f(): 1", complete=True, examples_pass=False)
        self.assertIn("не проходит примеры", render(result, True))
        self.assertEqual(render(dict(result, examples_pass=True), True), "def f(): 1")

    def test_progress_lines(self):
        done = dict(event="done", alias="a", method="think", value=None, status="limit", seconds=61)
        self.assertEqual(describe(done, True), "a · долгое размышление: нет ответа: limit (61 с)")
        start = dict(event="start", alias="a", method="code")
        self.assertEqual(describe(start, False), "a · program…")


class Check(unittest.TestCase):
    def test_russian_output_survives_a_legacy_encoding(self):
        done = subprocess.run(
            [sys.executable, "-m", "modular_core", "Сколько будет 2,5% от 30?"],
            env={**os.environ, "PYTHONIOENCODING": "cp1252"},
            cwd=Path(__file__).parent.parent,
            capture_output=True,
        )
        self.assertEqual((done.returncode, "Ответ" in done.stdout.decode()), (0, True), done.stderr)

    def test_every_model_is_tried(self):
        class Models:
            aliases = ["bad", "good"]

            def check(self, alias):
                if alias == "bad":
                    raise MemoryError("too big")
                return 2.0

        with redirect_stdout(StringIO()) as out:
            self.assertEqual(check(Models()), 1)
        self.assertEqual(out.getvalue(), "bad: FAILED. too big\ngood: OK, 2 s\n")


class Writing(unittest.TestCase):
    def test_review_and_revision(self):
        pool = Pool({DRAFT: "one <|x", REVIEW: "Say two.", REVISE: "two"})
        result = compose(pool, "request", "a", "b")
        self.assertEqual((result["answer"], result["revised"]), ("two", True))
        self.assertEqual([c[0] for c in pool.calls], ["a", "b", "a"])
        self.assertNotIn("<|", pool.calls[1][2])

    def test_draft_stays(self):
        for remarks in ("OK", "**ОК.**", "", RuntimeError()):
            with self.subTest(remarks=remarks):
                pool = Pool({DRAFT: "one", REVIEW: remarks})
                self.assertEqual(compose(pool, "r", "a", "b")["answer"], "one")
        self.assertEqual(compose(Pool({DRAFT: "one"}), "r", "a")["answer"], "one")
        pool = Pool({DRAFT: "one", REVIEW: "Bad.", REVISE: OSError()})
        self.assertEqual(compose(pool, "r", "a", "b")["answer"], "one")
        self.assertIsNone(compose(Pool({DRAFT: OSError()}), "r", "a", "b")["answer"])


class TestRuns(unittest.TestCase):
    wrong = "def double(x):\n    return x + x + (x > 2)"
    right = "```python\ndef double(x):\n    return 2 * x\n```"
    asserts = "assert double(2) == 4\nassert double(3) == 6"

    def test_failures_name_the_difference(self):
        self.assertEqual(
            failures(self.wrong, self.asserts), ["double(3) must give 6, but the program gives 7"]
        )
        self.assertEqual(failures(self.wrong, "assert double(1) == 2"), [])
        self.assertEqual(len(failures(self.wrong, "assert double() == 2")), 1)
        self.assertEqual(len(failures("while True: pass\ndef f(): 1", "assert f() == 2", 1)), 1)
        for nothing in ("NONE", "print(1)", "assert open('x') == 1", "not python"):
            self.assertIsNone(failures(self.wrong, nothing))

    def test_repair_is_kept_only_if_it_helps(self):
        for repaired, answer in ((self.right, self.right), ("def double(x): return 0", self.wrong)):
            with self.subTest(repaired=repaired):
                pool = Pool({DRAFT: self.wrong, EXAMPLES: self.asserts, REVISE: repaired})
                result = compose(pool, "r", "a", examples=True)
                self.assertEqual(result["answer"], answer)
                self.assertEqual(result["examples_pass"], answer == self.right)

    def test_another_model_copies_the_examples(self):
        pool = Pool({DRAFT: self.wrong, EXAMPLES: self.asserts, REVISE: self.right})
        self.assertTrue(compose(pool, "r", "a", examiner="b", examples=True)["examples_pass"])
        self.assertEqual([c[0] for c in pool.calls], ["a", "b", "a"])

    def test_text_and_missing_examples_fall_back_to_the_reviewer(self):
        pool = Pool({DRAFT: "a poem", REVIEW: "OK"})
        compose(pool, "r", "a", "b", examples=True)
        self.assertEqual([c[1] for c in pool.calls], [DRAFT, REVIEW])
        pool = Pool({DRAFT: self.wrong, EXAMPLES: "NONE", REVIEW: "OK"})
        compose(pool, "r", "a", "b", examples=True)
        self.assertEqual([c[1] for c in pool.calls], [DRAFT, EXAMPLES, REVIEW])


class Server(unittest.TestCase):
    def start(self, replies):
        self.pool = Pool(replies)
        server = make(Assistant(self.pool, team()), 0, heartbeat=0.05)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.port = server.server_port
        return server

    def request(self, method, path, body=None, **headers):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(connection.close)
        connection.request(method, path, None if body is None else json.dumps(body), headers)
        return connection.getresponse()

    def ask(self, **extra):
        messages = [dict(role="user", content="q?")]
        return self.request("POST", "/v1/chat/completions", dict(messages=messages, **extra))

    def test_plain_reply_and_models(self):
        self.start({SORT: "logic", "other": "Why.\nANSWER: 5"})
        self.assertEqual(
            json.load(self.request("GET", "/v1/models"))["data"][0]["id"], "modular-core"
        )
        data = json.load(self.ask())
        self.assertEqual(data["choices"][0]["message"]["content"], "Why.\n\n**Answer: 5**")

    def test_stream_shows_progress_and_stays_alive(self):
        self.start({SORT: "logic", "other": lambda: time.sleep(0.2) or "ANSWER: 5"})
        text = self.ask(stream=True).read().decode()
        self.assertIn(": still working", text)
        chunks = [json.loads(l[6:]) for l in text.splitlines() if l.startswith("data: {")]
        deltas = [c["choices"][0]["delta"] for c in chunks]
        self.assertIn("reasoning…", "".join(d.get("reasoning_content", "") for d in deltas))
        self.assertEqual("".join(d.get("content", "") for d in deltas), "**Answer: 5**")
        self.assertTrue(text.endswith("data: [DONE]\n\n"))

    def test_leaving_client_stops_the_work(self):
        self.start({SORT: "logic", "other": lambda: time.sleep(0.3) or "ANSWER: 5"})
        connection = HTTPConnection("127.0.0.1", self.port, timeout=10)
        body = dict(stream=True, messages=[dict(role="user", content="q?")])
        connection.request("POST", "/v1/chat/completions", json.dumps(body))
        connection.getresponse().close()
        connection.close()
        self.assertTrue(self.pool.cancelled.wait(5))

    def test_other_sites_are_refused(self):
        self.start({})
        for headers in (
            {"Origin": "https://example.com"},
            {"Origin": "null"},
            {"Host": "evil.test"},
        ):
            with self.subTest(headers=headers):
                self.assertEqual(self.request("GET", "/v1/models", **headers).status, 403)
        reply = self.request("GET", "/v1/models", Origin="http://localhost:3000")
        self.assertEqual(reply.getheader("Access-Control-Allow-Origin"), "http://localhost:3000")

    def test_bad_requests(self):
        self.start({SORT: ZeroDivisionError("boom")})
        for body in (
            [],
            {},
            {"messages": []},
            {"messages": [{"role": "assistant", "content": "x"}]},
        ):
            with self.subTest(body=body):
                self.assertEqual(self.request("POST", "/v1/chat/completions", body).status, 400)
        self.assertEqual(self.ask().status, 500)
        self.assertEqual(self.request("GET", "/x").status, 404)

    def test_history_is_trimmed_from_the_oldest(self):
        messages = [dict(role="system", content="Be brief.")]
        messages += [dict(role="user", content=f"{i} " + "x" * 2000) for i in range(5)]
        question, context = split(
            [*messages, dict(role="user", content=[dict(type="text", text="q")])]
        )
        self.assertEqual(question, "q")
        self.assertIn("Be brief.", context)
        self.assertNotIn("User: 0 ", context)
        self.assertIn("User: 4 ", context)
        with self.assertRaises(ValueError):
            split([dict(role="user", content=[dict(type="image_url")])])


if __name__ == "__main__":
    unittest.main()
