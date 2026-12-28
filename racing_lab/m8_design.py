"""Deterministic distance profiles and synthetic IMU/encoder disturbances."""

import numpy as np
from numba import njit

PROFILES = ("constant", "drop", "patch", "drying")
MODES = ("entry", "live", "clean", "noisy", "stress")


def cases(dev=False):
    rng = np.random.default_rng(81001 if dev else 81002)
    rows = []
    for i in range(12 if dev else 120):
        kind = i % 4
        high, low = rng.uniform(1.0, 1.06), rng.uniform(0.90, 0.93)
        start, end = [(rng.uniform(0.9, 1.06), 0), (high, low), (high, low), (low, high)][kind]
        onset = [800, rng.uniform(755, 845), rng.uniform(890, 934), rng.uniform(720, 825)][kind]
        rows.append(
            {
                "case": i + 1,
                "profile": PROFILES[kind],
                "start": round(float(start), 6),
                "target": round(float(end if kind else start), 6),
                "onset": round(float(onset), 4),
                "speed_delta_mps": round(float(rng.uniform(-3, 3)), 5),
                "lateral_m": round(float(rng.uniform(-1.4, 1.4)), 5),
                "noise_seed": int(rng.integers(2**31)),
            }
        )
    return rows


@njit(cache=True)
def surface(s, kind, start, target, onset):
    width = 170.0 if kind == 3 else 12.0
    mix = min(1.0, max(0.0, (s - onset) / width))
    if kind == 2:
        mix -= min(1.0, max(0.0, (s - onset - 50.0) / 24.0))
    return start + mix * (target - start)


def disturbances(seed, mode):
    # v, longitudinal and lateral acceleration, road wheel angle, missing flag.
    rng = np.random.default_rng(seed)
    intensity = {"noisy": 1.0, "stress": 3.0}.get(mode, 0.0)
    sd = np.array([0.20, 0.35, 0.35, 0.0015]) * intensity
    noise = (rng.normal(size=(3000, 4)) + 0.35 * rng.normal(size=4)) * sd
    missing = rng.random(3000) < 0.03 * intensity
    if mode == "stress":
        for start in rng.integers(350, 950, 3):
            missing[start : start + 25] = True
    return np.column_stack((noise, missing)), int(2 * intensity)
