"""Longer answers: draft, then optionally check and repair.

Two independent checks: another model reviews the draft, or a requested function is run
on the examples given in the request.
"""

import time

from .council import sandbox

DRAFT = (
    "Fulfil the request in its own language. Follow every stated requirement exactly: counts, "
    "order, length, required and forbidden words, names and formats. Reply with the finished "
    "result only, without comments about it."
)
REVIEW = (
    "You check a draft against a request. Compare it with every requirement silently. Then list "
    "only definite violations, at most five, one short line each: what is wrong -> how to fix it. "
    "Do not mention requirements that are met, do not think aloud, do not rewrite the draft. If "
    "nothing is violated, reply with exactly: OK"
)
EXAMPLES = (
    "The request asks for a Python function. Copy every example that the request itself gives "
    "into lines of the form: assert function(arguments) == expected\n"
    "Copy values exactly. Do not invent examples, do not define or call anything else. If the "
    "request gives no examples, reply with exactly: NONE"
)
REVISE = (
    "You receive a request, your draft and a reviewer's remarks. The reviewer can be wrong: apply "
    "only remarks that the request supports and keep everything else unchanged. Reply with the "
    "finished result only, in the language of the request, without comments about it."
)
CAPS = {"draft": 3072, "review": 512, "examples": 512, "revise": 3072, "rethink": 6144}


def review_prompt(request, draft):
    return f"REQUEST:\n{request}\n\nDRAFT:\n{draft}"


def revise_prompt(request, draft, remarks):
    return f"REQUEST:\n{request}\n\nDRAFT:\n{draft}\n\nREMARKS:\n{remarks}"


def clean(remarks):
    """Return None if the reviewer found nothing."""
    text = remarks.strip().strip("*.\"' ")
    return None if not text or text.lower() in ("ok", "ок") else remarks


def program(text):
    """Return the code of a reply that defines a function, fenced or bare."""
    source = sandbox.extract(text) or text
    return source if "def " in source and sandbox.check(source, sandbox.LIBRARY) is None else None


def compose(models, request, writer, reviewer=None, *, examples=False, on_event=None):
    """Return the draft unless a check leads to a complete and acceptable revision."""
    notify = on_event or (lambda **event: None)

    def ask(alias, method, system, prompt):
        notify(event="start", alias=alias, method=method)
        started = time.monotonic()
        # Model text may contain template markers, which the runtime refuses.
        prompt = prompt.replace("<|", "< |")
        try:
            reply = models.complete(
                alias, system, prompt, max_tokens=CAPS[method], thinking=method == "rethink"
            )
            status = "ok" if reply["stop"] == "eos" else "limit"
        except (OSError, RuntimeError, MemoryError) as exc:
            reply, status = {"text": ""}, type(exc).__name__
        notify(
            event="done",
            alias=alias,
            method=method,
            value=None,
            status=status,
            seconds=round(time.monotonic() - started, 1),
        )
        return reply["text"], status

    draft, status = ask(writer, "draft", DRAFT, request)
    result = dict(answer=draft or None, complete=status == "ok", revised=False)
    if status != "ok" or not draft:
        return result

    def revise(remarks, method="revise"):
        prompt = revise_prompt(request, result["answer"], remarks)
        text, status = ask(writer, method, REVISE, prompt)
        return text if status == "ok" else ""

    if examples and program(draft):
        asserts, status = ask(writer, "examples", EXAMPLES, request)
        asserts = sandbox.extract(asserts) or asserts
        failed = sandbox.failures(program(draft), asserts) if status == "ok" else None
        for method in ("revise", "rethink"):  # The slow attempt only if the quick one fails.
            if not failed:
                break
            text = revise("\n".join(failed), method)
            left = sandbox.failures(code, asserts) if (code := program(text)) else None
            # Keep a repair only if fewer examples fail than before.
            if left is None or len(left) >= len(failed):
                continue
            result.update(answer=text, revised=True)
            failed = left
        if failed is not None:
            result["examples_pass"] = not failed
            return result
    if reviewer is not None:
        remarks, status = ask(reviewer, "review", REVIEW, review_prompt(request, draft))
        if status == "ok" and clean(remarks) and (text := revise(remarks)):
            result.update(answer=text, revised=True)
    return result
