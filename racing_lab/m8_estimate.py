"""Causal grip filter. Inputs are sensor packets and nominal vehicle parameters only."""

from math import hypot, tan

from numba import njit

from .m3_env import limits


@njit(cache=True)
def update(p, estimate, variance, sample):
    # Random walk between informative observations. Ignore missing packets.
    variance = min(0.08**2, variance + 0.003**2)
    v, ax, ay, angle, pedal, missing = sample
    if missing:
        return estimate, variance, False
    capacity, _, drag = limits(p, v)
    demand = abs(tan(angle)) * v * v / p[1]
    if pedal < -0.16:
        # M2 scales the remaining longitudinal friction by the brake fraction.
        value = hypot((ax + drag) / pedal, ay) / capacity
        sigma = 0.008 + 0.45 / (-pedal * capacity)
    elif demand > capacity * 1.08 or (
        abs(ay) > 0.87 * capacity and demand > abs(ay) + 0.06 * capacity
    ):
        value = abs(ay) / capacity
        sigma = 0.025
    else:
        return estimate, variance, False
    if not 0.70 <= value <= 1.26:
        return estimate, variance, False
    innovation = value - estimate
    if abs(innovation) > 0.045:
        variance = max(variance, 0.022**2)
    gain = variance / (variance + sigma * sigma)
    estimate = max(0.9, min(1.06, estimate + gain * innovation))
    return estimate, (1 - gain) * variance, True


@njit(cache=True)
def conservative(estimate, variance):
    return max(0.90, estimate - 0.8 * variance**0.5)
