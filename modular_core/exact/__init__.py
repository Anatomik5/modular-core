"""Exact calculators. Each maps a fully recognized question to text, anything else to None."""

from . import intervals, percentages, units

SOLVERS = {
    "units": units.solve,
    "percentages": percentages.solve,
    "intervals": intervals.solve,
}
