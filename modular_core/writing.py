"""Longer answers: one model drafts, another looks for violations, the first repairs."""

import time

DRAFT = (
    "Fulfil the request in its own language. Follow every stated requirement exactly: counts, "
    "order, length, required and forbidden words, names and formats. Reply with the finished "
    "result only, without comments about it."
)
REVIEW = (
    "You check a draft against a request. Go through the requirements stated in the request one "
    "by one. List only definite violations and factual or programming errors, one per line, each "
    "with the exact correction. Do not praise, rewrite or invent new requirements. If there are "
    "none, reply with exactly: OK"
)
REVISE = (
    "You receive a request, your draft and a reviewer's remarks. The reviewer can be wrong: apply "
    "only remarks that the request supports and keep everything else unchanged. Reply with the "
    "finished result only, in the language of the request, without comments about it."
)
CAPS = {"draft": 3072, "review": 512, "revise": 3072}


def review_prompt(request, draft):
    return f"REQUEST:\n{request}\n\nDRAFT:\n{draft}"


def revise_prompt(request, draft, remarks):
    return f"REQUEST:\n{request}\n\nDRAFT:\n{draft}\n\nREMARKS:\n{remarks}"


def clean(remarks):
    """Return None if the reviewer found nothing."""
    text = remarks.strip().strip("*.\"' ")
    return None if not text or text.lower() in ("ok", "ок") else remarks


def compose(models, request, writer, reviewer=None, *, on_event=None):
    """Return the draft unless a complete revision replaces it."""
    notify = on_event or (lambda **event: None)

    def ask(alias, method, system, prompt):
        notify(event="start", alias=alias, method=method)
        started = time.monotonic()
        # Model text may contain template markers, which the runtime refuses.
        prompt = prompt.replace("<|", "< |")
        try:
            reply = models.complete(alias, system, prompt, max_tokens=CAPS[method])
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
    if reviewer is None or status != "ok" or not draft:
        return result
    remarks, status = ask(reviewer, "review", REVIEW, review_prompt(request, draft))
    if status != "ok" or clean(remarks) is None:
        return result
    text, status = ask(writer, "revise", REVISE, revise_prompt(request, draft, remarks))
    if status == "ok" and text:
        result.update(answer=text, revised=True)
    return result
