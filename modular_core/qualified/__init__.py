"""Dispatch each question to one writer with measured, domain-specific admission."""

from dataclasses import asdict, dataclass
import re

from ..core.exchange import question
from ..pipeline import SYSTEM
from ..runtime import LocalModels
from .profile import Profile, qualify

__all__ = ["Profile", "qualify", "QualifiedPipeline", "Decision", "ROLES"]

# Trusted host-side role descriptions. Patterns are not loaded from profile files.
_CODE = re.compile(
    r"\b(?:python\d*|javascript|typescript|sql|sqlite|html|css|bash|пайтон[ае]?|"
    r"(?:in|на|в)\s+(?:java|rust|питон[ае]?)|"
    r"программировани\w*|компилятор\w*|debug\w*|pseudocode|псевдокод\w*)\b|"
    r"\b(?:write|fix|execute|run|trace|output|prints?|returns?|explain|bug|напиш\w*|"
    r"исправ\w*|вывед\w*|напечат\w*|верн[её]т|объясни\w*|ошибк\w*)\b.{0,55}"
    r"\b(?:code|function|script|java|rust|код\w*|функци\w*|скрипт\w*|программ\w*)\b|"
    r"\b(?:print|console\.log|printf|range|len|println!)\s*\(|\bselect\b.+\bfrom\b|"
    r"\bdef\s+\w+\s*\(|\b(?:C\+\+|C#)(?!\w)",
    re.I,
)
_MATH = re.compile(
    r"\b(?:algebra|arithmetic|math(?:ematics)?|calculus|equation\w*|integral|derivative|"
    r"probability|fraction\w*|percentage|perimeter|hypotenuse|алгебр\w*|арифметик\w*|"
    r"математик\w*|уравнени\w*|интеграл\w*|производн\w*|вероятност\w*|дроб\w*|"
    r"процент\w*|периметр\w*|гипотенуз\w*)\b|"
    r"(?=.*\d\D+\d).*\b(?:how many|how much|сколько)\b|"
    r"(?=.*\d)(?:.*\b(?:calculate|compute|simplify|evaluate|solve|"
    r"average|ratio|total|area|remainder|sum|product|вычисл\w*|рассчит\w*|"
    r"посчита\w*|реши\w*|упрости\w*|средн\w*|площад\w*|сумм\w*|произведени\w*)\b|"
    r".*\d\s*%|.*\d\s*[+*/÷×−^]\s*\d|.*\d\s+[-]\s+\d)|"
    r"^(?:(?:what is|чему равно)\s+)?[0-9.(), ]+-[0-9.(), -]+[?]?$",
    re.I,
)
_META = re.compile(
    r"\b(?:translate|rewrite|paraphrase|poem|story|spelling|vocabulary|grammar|"
    r"переведи\w*|перевод\w*|перепиш\w*|перефраз\w*|стих\w*|рассказ\w*|грамматик\w*|"
    r"snake\w*|swallow\w*|reptile\w*|зме\w*|zoo|зоопарк\w*|without|вместо|игнориру\w*|"
    r"code of|iso|postal|zip code|код стран\w*|почтов\w*|кто|who|when|когда)\b",
    re.I,
)
ROLES = {"code": _CODE.search, "math": _MATH.search}


@dataclass(frozen=True, slots=True)
class Decision:
    alias: str
    domain: str | None
    reason: str


class QualifiedPipeline:
    """Use one trusted model pool. A failed writer never silently becomes another writer."""

    def __init__(self, profile, pool=None, *, roles=None, model_paths=None):
        if type(profile) is not Profile:
            raise ValueError("A qualification profile is required")
        self.profile = profile
        self.pool = pool
        self._roles = dict(ROLES if roles is None else roles)
        if not all(type(k) is str and callable(v) for k, v in self._roles.items()):
            raise ValueError("Expected a domain to predicate mapping")
        self._paths = model_paths
        self._checked = {}

    def route(self, text):
        question(text)
        base = self.profile.base
        if _META.search(text):
            return Decision(base, None, "ambiguous")
        matches = [name for name, predicate in self._roles.items() if predicate(text)]
        if len(matches) != 1:
            return Decision(base, None, "mixed" if matches else "general")
        domain = matches[0]
        winner = self.profile.winners.get(domain)
        if winner is None:
            return Decision(base, domain, "not_qualified")
        return Decision(winner, domain, "qualified")

    def answer(self, text):
        if self.pool is None:
            raise RuntimeError("A local writer is required for generation")
        decision = self.route(text)
        if self.profile.pinned:
            paths = self.pool._models if isinstance(self.pool, LocalModels) else self._paths
            if paths is None:
                raise ValueError("A pinned profile requires model paths")
            self.profile._verify(paths, decision.alias, self._checked)
        reply = self.pool.complete(decision.alias, SYSTEM, text, max_tokens=96)
        return dict(reply, decision=asdict(decision))
