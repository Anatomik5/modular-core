"""Choose between an exact calculator, the council and the writer for one question."""

import re

from . import exact
from .council import Council
from .session import Journal, Session
from .team import KINDS
from .writing import compose

SORT = (
    "Classify the user's request. Do not answer it. Reply with exactly one word.\n"
    "compute - the answer is a number, time or date found by calculating or counting\n"
    "code - what a given program, query or expression returns\n"
    "logic - a puzzle solved by deduction from the given conditions\n"
    "fact - one name, word or value known from general knowledge\n"
    "text - anything that needs sentences, a list, an explanation, a translation, advice, "
    "conversation, or a program to be written"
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
    "rethink": ("исправление с размышлением", "revision with thinking"),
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
    if result["kind"] == "text":
        cut = "\n\n[ответ обрезан]" if russian else "\n\n[the answer was cut short]"
        return result["answer"] + ("" if result["complete"] else cut)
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
        """Ask for the kind of question. None means the general plan."""
        try:
            reply = session.complete(self.team.sorter, SORT, text, 16)
        except (OSError, RuntimeError, MemoryError):
            return None
        words = re.findall("[a-z]+", reply["text"].lower())
        return words[0] if words and words[0] in KINDS else None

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
        if kind == "text":
            made = compose(
                session,
                text,
                self.team.writer,
                self.team.reviewer,
                examples=self.team.run_examples,
                on_event=on_event,
            )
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
