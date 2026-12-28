"""Lag diagnostics for evenly sampled motion traces, using a fixed overlap."""

from dataclasses import dataclass
from math import isfinite, sqrt
from statistics import fmean
from typing import Sequence


@dataclass(frozen=True)
class Delay:
    lag_ms: float
    correlation: float
    runner_up: float


def _centered_unit(values: Sequence[float]) -> list[float] | None:
    center = fmean(values)
    delta = [value - center for value in values]
    norm = sqrt(sum(value * value for value in delta))
    if norm < 1e-9:
        return None
    return [value / norm for value in delta]


def estimate_delay(
    reference: Sequence[float],
    output: Sequence[float],
    *,
    interval_ms: float,
    max_shift: int,
) -> Delay | None:
    """Scan both signs of the lag. Positive means output follows the reference.

    The streams must start on the same clock and use the same sample interval.
    Returns None for a flat signal or too few samples. A high runner-up near the
    winning score suggests a periodic or ambiguous signal.
    """
    if type(max_shift) is not int or max_shift < 1:
        raise ValueError("max_shift must be a positive number of samples")
    if not isfinite(interval_ms) or interval_ms <= 0:
        raise ValueError("interval_ms must be finite and positive")
    if len(reference) != len(output):
        raise ValueError("Input streams must have matching lengths")
    if not all(isfinite(value) for trace in (reference, output) for value in trace):
        raise ValueError("Both traces must be finite")
    start, stop = max_shift, len(reference) - max_shift
    if stop - start < 10:
        return None
    a = _centered_unit(reference[start:stop])
    if a is None:
        return None
    scores = []
    for shift in range(-max_shift, max_shift + 1):
        b = _centered_unit(output[start + shift : stop + shift])
        if b is None:
            return None
        score = sum(x * y for x, y in zip(a, b))
        scores.append((min(1.0, max(-1.0, score)), shift))
    scores.sort(key=lambda pair: (-pair[0], abs(pair[1])))
    best, shift = scores[0]
    return Delay(interval_ms * shift, best, scores[1][0])
