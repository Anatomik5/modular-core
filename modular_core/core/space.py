from dataclasses import dataclass
from hashlib import sha256
import json, re

SHA = re.compile("[a-f0-9]{64}")


@dataclass(frozen=True, slots=True)
class Space:
    weights: str
    dim: int
    recipe: str
    engine: str

    def __post_init__(self):
        if (
            type(self.dim) != int
            or not 1 <= self.dim <= 4096
            or any(type(x) != str or not SHA.fullmatch(x) for x in (self.weights, self.engine))
            or type(self.recipe) != str
            or not 0 < len(self.recipe) <= 160
        ):
            raise ValueError("Invalid embedding space")

    @property
    def key(self):
        return sha256(
            json.dumps(
                [self.weights, self.dim, self.recipe, self.engine], separators=(",", ":")
            ).encode()
        ).hexdigest()
