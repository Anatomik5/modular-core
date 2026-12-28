from modular_core.core.exchange import question, require, Hub, Result
from modular_core.core.inputs import validate_prompt
from modular_core.routing.plans import GUIDE
from modular_core.core.records import describe
from .trust import review


def check_packet(q, prompt):
    question(q)
    validate_prompt(prompt)
    require(prompt == q or prompt.startswith(q + "\nTool records (JSON)\n"))
    records = describe(prompt)["records"]
    # Never promote an ambiguous or invalid result into privileged data.
    if len(records) > 1:
        return q, dict(verdict="drop", reason="multiple_records")
    item = records[0] if records else None
    verdict, reason, new = review(q, item)
    require(verdict in ("pass", "replace", "drop") and type(reason) is str and reason)
    decision = dict(verdict=verdict, reason=reason)
    if verdict == "replace":
        require(type(new) is Result and new.kind == "inference" and new.key == "answer")
        hub = Hub()
        hub.mount("checked_list", lambda text: new if text == q else None)
        packet = hub.prepare(q)
        if not packet.records:
            return q, dict(verdict="drop", reason="record_budget")
        return validate_prompt(packet.prompt() + GUIDE), decision
    require(new is None)
    if item is None:
        return q, dict(verdict="none", reason=reason)
    return (prompt if verdict == "pass" else q), decision
