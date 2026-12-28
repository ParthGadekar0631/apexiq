"""Fresh distance profiles for frozen-policy transfer."""

import numpy as np

from .m8_design import PROFILES

MODES = ("planner", "aware", "live", "clean", "noisy", "stress")


def cases(dev=False):
    rng = np.random.default_rng(91001 if dev else 91002)
    rows = []
    for i in range(8 if dev else 60):
        kind = i % 5
        hi, lo = rng.uniform(1.0, 1.06), rng.uniform(0.90, 0.93)
        start = lo if kind == 4 else hi
        if kind == 0:
            start = rng.uniform(0.90, 1.06)
        onset = rng.uniform(
            *[(1400, 1500), (1280, 1520), (1920, 2050), (2090, 2140), (1880, 1990)][kind]
        )
        rows.append(
            {
                "case": i + 1,
                "group": ("constant", "curva", "drop", "patch", "drying")[kind],
                "profile": PROFILES[(0, 1, 1, 2, 3)[kind]],
                "start": round(float(start), 5),
                "target": round(float((start, lo, lo, lo, hi)[kind]), 5),
                "onset": round(float(onset), 5),
                "speed_delta_mps": round(float(rng.uniform(-3, 3)), 5),
                "lateral_m": round(float(rng.uniform(-1.4, 1.4)), 5),
                "noise_seed": int(rng.integers(2**31)),
            }
        )
    return rows
