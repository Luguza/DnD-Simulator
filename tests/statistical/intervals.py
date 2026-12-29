"""The two intervals a measurement is compared with (DESIGN.md § Testing):
Wilson's for a rate and Student's t for a mean."""

import math
from collections.abc import Sequence
from statistics import NormalDist, fmean, stdev
from typing import Final, NamedTuple

__all__ = ["CONFIDENCE", "Interval", "student_t", "t_quantile", "wilson"]

CONFIDENCE: Final = 0.9999
"""How often an interval holds the true value. One correct declaration in ten
thousand is refused, on seeds that never change."""


class Interval(NamedTuple):
    """A measured value and the bounds around it."""

    value: float
    low: float
    high: float

    @property
    def half_width(self) -> float:
        return (self.high - self.low) / 2

    def holds(self, value: float) -> bool:
        # Values that never vary leave an interval no wider than their rounding.
        slack = 1e-9 * max(1.0, abs(value))
        return self.low - slack <= value <= self.high + slack


def _z(confidence: float) -> float:
    return NormalDist().inv_cdf((1 + confidence) / 2)


def wilson(hits: int, trials: int, confidence: float = CONFIDENCE) -> Interval:
    """The rate `hits / trials`. Raises `ValueError` for no trials."""
    if trials < 1:
        raise ValueError("a rate needs at least one trial")
    z = _z(confidence)
    rate = hits / trials
    shrunk = 1 + z * z / trials
    middle = (rate + z * z / (2 * trials)) / shrunk
    half = z / shrunk * math.sqrt(rate * (1 - rate) / trials + (z / trials) ** 2 / 4)
    return Interval(rate, middle - half, middle + half)


def t_quantile(freedom: int, confidence: float = CONFIDENCE) -> float:
    """Student's two-sided quantile, by the Cornish-Fisher expansion about the
    normal one. Raises `ValueError` below 30 degrees of freedom, where the
    expansion is no longer close."""
    if freedom < 30:
        raise ValueError(f"the expansion needs 30 degrees of freedom, got {freedom}")
    z = _z(confidence)
    return (
        z
        + (z**3 + z) / (4 * freedom)
        + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * freedom**2)
        + (3 * z**7 + 19 * z**5 + 17 * z**3 - 15 * z) / (384 * freedom**3)
    )


def student_t(values: Sequence[float], confidence: float = CONFIDENCE) -> Interval:
    """The mean of independent `values`."""
    mean = fmean(values)
    half = t_quantile(len(values) - 1, confidence) * stdev(values)
    half /= math.sqrt(len(values))
    return Interval(mean, mean - half, mean + half)
