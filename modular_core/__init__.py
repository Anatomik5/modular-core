"""Combine local models: solve independently, compare, and spend more only on disagreement."""

from .council import METHODS, Council, Method, Step, default_plan
from .runtime import LocalModels

__all__ = ["METHODS", "Council", "LocalModels", "Method", "Step", "default_plan"]
