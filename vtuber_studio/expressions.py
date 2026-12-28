"""Independent expression channels. The wardrobe never owns these values."""

from math import isfinite


def apply_gain(sample: float | None, gain: float) -> float | None:
    """Scale one normalized channel, preserving missing samples and clamping overflow."""
    if not isfinite(gain) or gain < 0:
        raise ValueError("Gain must be finite and non-negative")
    if sample is None:
        return None
    if not 0 <= sample <= 1:
        raise ValueError("Expected a normalized sample")
    return min(1.0, sample * gain)
