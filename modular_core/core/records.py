import json
from .exchange import digest


def describe(prompt):
    _, _, payload = prompt.partition("\nTool records (JSON)\n")
    records = json.JSONDecoder().raw_decode(payload)[0] if payload else []
    return dict(packet=digest(prompt), records=records)
