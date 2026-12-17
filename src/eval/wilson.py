"""Wilson score interval for a success proportion (meeting 5, part 5)."""
from __future__ import annotations

import math


def wilson_interval(c: int, n: int, z: float = 1.96) -> tuple[float, float, float]:
    """Return (p_hat, lower, upper) for c successes out of n runs."""
    if n <= 0:
        return 0.0, 0.0, 0.0
    p = c / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return p, max(0.0, center - half), min(1.0, center + half)


def intervals_overlap(a: tuple[float, float, float], b: tuple[float, float, float]) -> bool:
    """True if the two Wilson intervals overlap (difference not conclusive at this n)."""
    return a[1] <= b[2] and b[1] <= a[2]
