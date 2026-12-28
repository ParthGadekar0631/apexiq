"""Independent deterministic splits for grip-conditioned policies."""

import numpy as np

from .m4_design import scenarios
from .m6_design import split


def cases():
    def draw(seed, n, high):
        rng = np.random.default_rng(seed)
        a = rng.uniform([0.90, -3, -1.4], [high, 3, 1.4], (n, 3))
        if seed == 71001:
            a[:4, 0] = [0.9, 0.9, 0.905, 1.06]
            a[4:8, 0] = rng.uniform(0.91, 0.95, 4)
        return [
            {
                "case": i + 1,
                "grip_scale": round(float(g), 5),
                "speed_delta_mps": round(float(v), 5),
                "lateral_m": round(float(y), 5),
            }
            for i, (g, v, y) in enumerate(a)
        ]

    dev = draw(71001, 16, 1.06)
    groups = {"uniform": draw(71002, 120, 1.06), "low": draw(71003, 40, 0.93)}
    old = scenarios()
    a, b = split()
    combined = dev + groups["uniform"] + groups["low"] + old + a + b
    if len({(c["grip_scale"], c["speed_delta_mps"], c["lateral_m"]) for c in combined}) != len(
        combined
    ):
        raise ValueError("Overlapping scenarios")
    groups["regression"] = [b[104], old[96]]
    return dev, groups


def domains(seed, n):
    rng = np.random.default_rng(72000 + seed)
    values = rng.uniform([0.90, -3, -1.4], [1.06, 3, 1.4], (n, 3))
    values[::2, 0] = rng.uniform(0.90, 0.93, len(values[::2]))
    return values
