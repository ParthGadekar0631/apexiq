"""Development and held-out starts plus checkpoint selection for M6."""

from dataclasses import dataclass
from math import inf

import numpy as np

from .m4_design import scenarios


def split():
    def draw(seed, count):
        rng = np.random.default_rng(seed)
        return [
            {
                "case": i + 1,
                "grip_scale": round(float(g), 5),
                "speed_delta_mps": round(float(v), 5),
                "lateral_m": round(float(y), 5),
            }
            for i, (g, v, y) in enumerate(rng.uniform([0.9, -3, -1.4], [1.06, 3, 1.4], (count, 3)))
        ]

    dev, test = draw(61001, 12), draw(61002, 120)
    combined = dev + test + scenarios()
    if len({(c["grip_scale"], c["speed_delta_mps"], c["lateral_m"]) for c in combined}) != len(
        combined
    ):
        raise ValueError("Duplicate scenario")
    return dev, test


@dataclass
class Stopper:
    best: int = 0
    invalid: float = inf
    loss: float = inf
    stale: int = 0

    def update(self, step, invalid, loss):
        if invalid < self.invalid or (invalid == self.invalid and self.loss - loss > 0.0005):
            self.best, self.invalid, self.loss, self.stale = step, invalid, loss, 0
        else:
            self.stale += 1
        return step >= 250000 or (step >= 25000 and self.stale >= 4)
