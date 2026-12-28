"""Pure selection and rendering shared by the console, trial and audit."""

from dataclasses import dataclass
from modular_core.core.exchange import digest, question, Hub, require
from modular_core.core.inputs import validate_prompt
from modular_core.routing.plans import accept, compose, route, GUIDE
from modular_core.core.records import describe
from .policy import decide, guard


@dataclass(frozen=True, slots=True)
class Choice:
    action: str
    role: str | None = None
    raw: str | None = None


def choose(q):
    question(q)
    role = route(q)
    if role is None:
        return Choice("skip")
    action, raw = decide(q)
    require(action in ("rule", "neural", "skip"))
    if action == "rule":
        require(type(raw) is str and accept(q, role, raw) is not None)
        return Choice("rule", role, raw)
    if action == "neural":
        return Choice(action, role)
    return Choice("skip", role)


def prepare(q, proposal=None):
    choice = choose(q)
    note = dict(action=choice.action, role=choice.role, operation=None, status="skipped")
    if choice.action == "rule":
        # The record identifies an algorithmic provider distinct from either model.
        hub = Hub()
        hub.mount("rule", lambda text: accept(text, choice.role, choice.raw))
        packet = hub.prepare(q)
        if packet.records:
            note.update(operation=choice.raw, status="accepted")
            return validate_prompt(packet.prompt() + GUIDE), note
        note["status"] = "declined"
    elif choice.action == "neural":
        note["status"] = "pending" if proposal is None else "declined"
        if (
            type(proposal) is dict
            and proposal.get("question") == digest(q)
            and proposal.get("engine") == choice.role
            and proposal.get("stop") == "eos"
            and type(proposal.get("text")) is str
            and len(proposal["text"]) <= 100
        ):
            raw = proposal["text"]
            op = guard(q, raw)
            if op is not None:
                prompt = compose(q, "proposal", dict(proposal, text=op))
                if any(x["source"] == choice.role for x in describe(prompt)["records"]):
                    note.update(status="accepted", operation=op)
                    return prompt, note
    return compose(q, "trace"), note
