"""Host-supplied capabilities. Costs are relative dispatch units, not timings."""

from dataclasses import dataclass
import re
from ..core.exchange import digest, dump, plain, require


@dataclass(frozen=True, slots=True)
class Specialist:
    source: str
    alias: str
    description: str
    terms: tuple[str, ...]
    cost: int = 1
    revision: str = "1"

    def __post_init__(self):
        require(type(self.source) is str and re.fullmatch(r"[a-z][a-z0-9_-]{0,24}", self.source))
        require(self.source not in ("tools", "units", "percentages", "intervals"))
        require(
            type(self.alias) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", self.alias)
        )
        plain(self.description, 320)
        plain(self.revision, 64)
        require(type(self.cost) is int and 1 <= self.cost <= 64)
        require(type(self.terms) is tuple and 0 < len(self.terms) <= 128)
        for term in self.terms:
            plain(term, 64)
            require(re.fullmatch(r"\w+\*?", term))


def defaults(reasoner="reasoner", coder="coder"):
    """Set versioned aliases or bump revision when replacing a model in an active session."""
    return (
        Specialist(
            "reasoner",
            reasoner,
            "Check logic, causes and quantities. Identify a decisive condition, relation or counterexample.",
            tuple(
                (
                    "if unless only every either neither both imply implies must possible "
                    "always never necessarily true false why explain compare difference cause* happen* "
                    "probability chance many total remain* average ratio percent* increase* decrease* "
                    "если тогда лишь только кажд* все любой возмож* обязательн* следует верно истин* "
                    "всегда иногда нельзя можно может почему объясн* причин* отлич* разниц* сравн* "
                    "произойд* вероятност* шанс* сколько всего остал* средн* отношен* процент*"
                ).split()
            ),
        ),
        Specialist(
            "coder",
            coder,
            "Trace source code and data flow. Identify the relevant rule, value change or failure mode.",
            tuple(
                (
                    "python javascript typescript rust java sql html css bash git json print console "
                    "output code function* return* loop* string* index* slice* array* query "
                    "class dict exception* error* bug* debug* regex sort* compil* "
                    "код питон* пайтон* вывед* напечата* вернёт вернет функци* цикл* "
                    "индекс* срез* массив* исключен* ошибк* сортиров*"
                ).split()
            ),
        ),
    )


def select(text, specialists, budget):
    """Rank lexical matches per cost, break ties by cost then declaration order."""
    words = set(re.findall(r"\w+", text.casefold()))
    ranked = []
    for index, s in enumerate(specialists):
        hits = sum(
            any(w.startswith(term[:-1]) for w in words) if term.endswith("*") else term in words
            for term in {t.casefold() for t in s.terms}
        )
        if hits and s.cost <= budget:
            ranked.append((-hits / s.cost, s.cost, index, s))
    # Keep space for all selected records in the existing writer context.
    remaining = 2
    for _, cost, _, s in sorted(ranked):
        if cost <= budget:
            yield s
            budget -= cost
            remaining -= 1
            if not remaining:
                break


@dataclass(frozen=True, slots=True)
class Job:
    source: str
    alias: str
    system: str
    prompt: str
    max_tokens: int
    key: str


def make_job(s, text):
    system = (
        f"{s.description} Give a single testable intermediate insight in at most 14 words. "
        "Use the question's language. Do not give just a final answer or instructions. "
        "If unsure or outside your specialty, reply SKIP."
    )
    limit = 48
    key = digest(dump(["advice/v1", s.source, s.alias, s.revision, system, text, limit]))
    return Job(s.source, s.alias, system, text, limit, key)
