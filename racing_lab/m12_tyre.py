"""Lumped effective tread temperature in Celsius and irreversible fractional wear."""

import numpy as np
from numba import njit


@njit(cache=True)
def factor(temp, wear):
    return 1.0 - min(0.045, 0.000055 * (temp - 94.0) ** 2) - 0.06 * wear


@njit(cache=True)
def advance(temp, wear, speed, slip, ay, applied, road):
    # Dissipation proxy from lateral slip power and longitudinal effort.
    heat = speed * (abs(ay * np.tan(slip)) + 0.55 * abs(applied) ** 2)
    cooling = (0.0014 + 0.000044 * speed) * (temp - road)
    temp += 0.01 * (0.011 * heat - cooling)
    wear = min(
        1.0,
        wear + 0.01 * (speed * 0.000002 + 0.000004 * heat) * (1.0 + max(0.0, temp - 100.0) * 0.035),
    )
    return temp, wear


def cases(stream, count):
    rng = np.random.default_rng(stream)
    for i in range(count):
        j = i % 6
        temperature = (94, 72, 110, 96, 92, 98)[j] + rng.uniform(-3, 3)
        wear = rng.uniform(0.32, 0.47) if j == 3 else rng.uniform(0.01, 0.16)
        onset = rng.uniform(2420, 2560) if j == 4 else rng.uniform(2700, 2820)
        start = rng.uniform(1.0, 1.05)
        yield {
            "case": i + 1,
            "group": ("prime", "cold", "hot", "worn", "lesmo1", "lesmo2")[j],
            "start": round(start, 5),
            "target": round(start if j < 4 else rng.uniform(0.978, 0.99), 5),
            "onset": round(onset, 5),
            "temp": round(temperature, 5),
            "wear": round(wear, 5),
            "road": round(rng.uniform(24, 45), 5),
            "lateral_m": round(rng.uniform(-1.4, 1.4), 5),
            "speed_delta_mps": round(rng.uniform(-3, 3), 5),
            "noise_seed": int(rng.integers(2**31)),
        }
