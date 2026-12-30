"""Choose between an exact calculator, the council and the writer for one question."""

import re

from . import exact
from .council import Council
from .session import Journal, Session
from .writing import compose

# Judges only what decides the path. Finer kinds were wrong too often to rely on.
SORT = (
    "Judge the length of the final answer to a request, not the work needed to find it. "
    "Never answer the request itself. Reply with one word: value, text or program.\n"
    "value - the final answer is one number, time, date, name, word or short output\n"
    "text - the final answer is sentences, a list, a letter, a translation, an explanation, "
    "or a conversation\n"
    "program - the final answer is code to be written or corrected\n\n"
    "Examples:\n"
    "A shop sells 3 boxes of 12 pens and 5 single pens. How many pens? -> value\n"
    "What does this program print? for i in range(3): print(i) -> value\n"
    "Three friends sit in a row. Anna is not first. Who is in the middle? -> value\n"
    "Как называется столица Перу? -> value\n"
    "Write a Python function that reverses a string. -> program\n"
    "Напиши письмо соседям о ремонте. -> text\n"
    "Why is the sky blue? -> text\n"
    "Hi! How are you? -> text"
)
_LABELS = {
    "code": ("программа", "program"),
    "reason": ("рассуждение", "reasoning"),
    "think": ("долгое размышление", "long thinking"),
    "sort": ("тип вопроса", "kind of question"),
    "draft": ("черновик", "draft"),
    "review": ("проверка", "review"),
    "examples": ("примеры из условия", "examples from the request"),
    "revise": ("исправление", "revision"),
}
_ANSWER_LINE = re.compile(r"\n*[^\n]*(?:ANSWER|ОТВЕТ)\s*[*_`]*\s*[:=：][^\n]*\s*$", re.I)


def _russian(text):
    return bool(re.search("[а-яё]", text, re.I))


def describe(event, russian):
    """One progress line for people."""
    label = _LABELS.get(event["method"], (event["method"],) * 2)[not russian]
    line = f"{event['alias']} · {label}"
    if event["event"] == "start":
        return line + "…"
    outcome = event["value"] or {"ok": "готово" if russian else "done"}.get(
        event["status"], ("нет ответа: " if russian else "no answer: ") + event["status"]
    )
    return f"{line}: {outcome} ({event['seconds']:.0f} {'с' if russian else 's'})"


def render(result, russian):
    """Final text for people. Say plainly when the answer is not confirmed."""
    if result["answer"] is None:
        return "Ответ найти не удалось." if russian else "No answer was found."
    if result["kind"] in ("text", "program"):
        cut = "\n\n[ответ обрезан]" if russian else "\n\n[the answer was cut short]"
        failed = (
            "\n\n[программа не проходит примеры из запроса]"
            if russian
            else "\n\n[the program fails examples from the request]"
        )
        return (
            result["answer"]
            + ("" if result["complete"] else cut)
            + (failed if result.get("examples_pass") is False else "")
        )
    parts = [result["explanation"]] if result.get("explanation") else []
    parts.append(f"**{'Ответ' if russian else 'Answer'}: {result['answer']}**")
    if not result["agreed"]:
        parts.append(
            "Независимые попытки не сошлись, ответ стоит проверить."
            if russian
            else "Independent attempts did not agree. Check this answer."
        )
    return "\n\n".join(parts)


class Assistant:
    """`models` is an open pool, `team` comes from team.load."""

    def __init__(self, models, team, *, solvers=exact.SOLVERS):
        self.models, self.team, self.solvers = models, team, dict(solvers)
        self.journal = Journal(team.journal) if team.journal else None

    def session(self):
        return Session(self.models, journal=self.journal, minutes=self.team.minutes)

    def sort(self, session, text):
        """Return "text" or "program" for a longer answer. None means the council."""
        prompt = (
            f"REQUEST:\n{text}\n\n"
            "END OF REQUEST. Is its final answer a value, a text or a program? One word:"
        )
        try:
            reply = session.complete(self.team.sorter, SORT, prompt, 8)
        except (OSError, RuntimeError, MemoryError):
            return None
        words = re.findall("[a-z]+", reply["text"].lower())
        return words[0] if words and words[0] in ("text", "program") else None

    def answer(self, question, *, context="", kind=None, think=True, on_event=None, session=None):
        """`context` is earlier conversation. Calculators see only the question itself."""
        session = session or self.session()
        for name, solver in self.solvers.items():
            if (value := solver(question)) is not None:
                return dict(
                    kind="exact", answer=value, support=1, agreed=True, explanation="", source=name
                )
        text = f"{context}\n\n{question}" if context else question
        if kind is None:
            if on_event:
                on_event(event="start", alias=self.team.sorter, method="sort")
            kind = self.sort(session, text)
        if kind in ("text", "program"):
            writers = [self.team.writer]
            if kind == "program" and self.team.coder not in (None, self.team.writer):
                writers.insert(0, self.team.coder)
            for writer in writers:  # The coder may not fit into memory. Then the writer steps in.
                made = compose(
                    session,
                    text,
                    writer,
                    self.team.reviewer,
                    examiner=self.team.writer,
                    examples=self.team.run_examples,
                    on_event=on_event,
                )
                if made["answer"] is not None:
                    break
            return dict(kind=kind, **made)
        plan = self.team.plan_for(kind, think=think)
        council = Council(session, plan, quorum=self.team.quorum, on_event=on_event)
        result = council.solve(text)
        return dict(kind=kind, explanation=self._explain(result), **result)

    @staticmethod
    def _explain(result):
        # Only reasoning that led to the chosen answer may accompany it.
        for v in result["votes"]:
            if v.value is not None and v.value == result["answer"] and v.method != "code":
                return _ANSWER_LINE.sub("", v.text).strip()
        return ""
