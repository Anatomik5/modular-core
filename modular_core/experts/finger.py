"""Dimensionless one-finger dynamics with a neutral resting equilibrium at zero.

Each step holds surface temperature and normal force constant. The thermal,
load and adaptation rates are simulation design choices, without biological
calibration. Adaptation describes pressure sensitivity only.
"""

from dataclasses import dataclass
from math import expm1
from sys import float_info


def _check(value, low, high, name):
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError(f"Invalid {name}")


@dataclass(frozen=True, slots=True)
class State:
    t: float = 0.0
    load: float = 0.0
    adapt: float = 0.0

    def __post_init__(self):
        _check(self.t, -1, 1, "temperature")
        _check(self.load, 0, 1, "load")
        _check(self.adapt, 0, 1, "adaptation")


def cost(state: State) -> float:
    """Assigned deviation cost, independent of receptor adaptation."""
    return state.t**2 + 0.5 * state.load**2


def _relax(initial, target, rate, duration):
    # Exact solution of x' = rate * (target - x), including very small steps.
    fraction = -expm1(-rate * duration)
    return initial + fraction * (target - initial)


def step(
    state: State,
    surface: float | None,
    duration: float,
    force: float = 0.3,
    *,
    ambient: float = 0.0,
):
    """Advance one interval, returning a fresh state and endpoint signals.

    Surface and ambient temperatures are in [-1, 1], force F in [0, 1].
    A missing surface sets F to zero. A surface at S = 0 still conducts heat.
    The signed surface flux excludes heat exchange with the ambient bath.
    Deltas measure changes across the entire interval.
    """
    if not isinstance(state, State):
        raise ValueError("Expected a finger State")
    _check(duration, 0, float_info.max, "duration")
    _check(force, 0, 1, "force")
    _check(ambient, -1, 1, "ambient temperature")
    if surface is None:
        surface, force = 0.0, 0.0
    _check(surface, -1, 1, "surface temperature")

    # T' = k(S - T) + 0.25(ambient - T).  A' = 1.2F(1 - A) - 0.25A.
    k = 2.5 * force
    drive = 1.2 * force
    end = State(
        t=_relax(state.t, (k * surface + 0.25 * ambient) / (k + 0.25), k + 0.25, duration),
        load=_relax(state.load, force, 0.65, duration),
        adapt=_relax(state.adapt, drive / (drive + 0.25), drive + 0.25, duration),
    )
    return end, dict(
        force=force,
        intensity=force,
        adapted=force * (1 - end.adapt),
        heat_flux=k * (surface - end.t),
        delta_t=end.t - state.t,
        delta_load=end.load - state.load,
        delta_cost=cost(end) - cost(state),
        unpleasantness=None,
        pain=None,
    )
