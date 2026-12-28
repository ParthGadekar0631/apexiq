"""Fresh distance profiles for frozen-policy transfer."""

import numpy as np

from .m8_design import PROFILES

MODES = ("aware", "m8", "live", "clean", "noisy", "stress")


def cases(dev=False):
    rng = np.random.default_rng(101001 if dev else 101002)
    rows = []
    for i in range(8 if dev else 60):
        kind = i % 6
        hi, lo = rng.uniform(1.0, 1.06), rng.uniform(0.90, 0.93)
        start = lo if kind == 4 else hi
        if kind == 0:
            start = rng.uniform(0.90, 1.06)
        onset = rng.uniform(
            *[(1400, 1500), (1280, 1520), (1920, 2050), (2090, 2140), (1880, 1990), (755, 825)][
                kind
            ]
        )
        rows.append(
            {
                "case": i + 1,
                "group": ("constant", "curva", "drop", "patch", "drying", "early")[kind],
                "profile": PROFILES[(0, 1, 1, 2, 3, 1)[kind]],
                "start": round(float(start), 5),
                "target": round(float((start, lo, lo, lo, hi, lo)[kind]), 5),
                "onset": round(float(onset), 5),
                "speed_delta_mps": round(float(rng.uniform(-3, 3)), 5),
                "lateral_m": round(float(rng.uniform(-1.4, 1.4)), 5),
                "noise_seed": int(rng.integers(2**31)),
            }
        )
    return rows


def disturbances(seed, mode):
    rng = np.random.default_rng(seed)
    intensity = {"noisy": 1, "m8": 1, "stress": 3}.get(mode, 0)
    sd = np.array([0.20, 0.35, 0.35, 0.0015]) * intensity
    noise = (rng.normal(size=(6000, 4)) + 0.35 * rng.normal(size=4)) * sd
    missing = rng.random(6000) < 0.03 * intensity
    if mode == "stress":
        for start in [*rng.integers(350, 950, 3), *rng.integers(2600, 3100, 3)]:
            missing[start : start + 25] = True
    return np.column_stack((noise, missing)), 2 * intensity
