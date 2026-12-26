"""Recover M1's matched laps, fitting only to the early development block."""

import json
from pathlib import Path

import numpy as np

from .m1 import profile
from .m1_quality import LENGTH, eligible, screen
from .m1_source import DATA, DRIVERS, ROOT, context, load

M1 = ROOT.parent / "docs/racing-lab/m1/manifest.json"
TRAIN = (10, 11, 12, 15, 16, 17, 19)
TEST = (21, 25, 27, 29)


def calibrate(v1: Path):
    ref = json.loads(M1.read_bytes())
    ctx = context(v1)
    if ref["matched"] != list(TRAIN + TEST):
        raise ValueError("Unexpected M1 split")
    traces = {}
    for d, name in DRIVERS.items():
        folder = DATA / ref["sources"][name]["car_data"]["run_id"]
        tables = load(folder, d)
        if json.loads((folder / "ready.json").read_bytes()) != ref["sources"][name]:
            raise ValueError("Different telemetry snapshot")
        rows, raw, _ = screen(ctx, tables, d)
        for n in TRAIN + TEST:
            if not any(r["lap"] == n and eligible(r) for r in rows):
                raise ValueError("Lap no longer eligible")
            traces[d, n] = raw[n]
    train = [(d, n) for d in (1, 4) for n in TRAIN]
    anchor = float(np.median([traces[k]["sector"] * LENGTH / traces[k]["lap"] for k in train]))
    observations = {}
    peaks = []
    turn_stations = []
    for key, tr in traces.items():
        d, n = key
        metrics, v, samples = profile(tr, anchor)
        (sector,) = [
            r["duration_sector_1"]
            for r in ctx["laps"]
            if r["driver_number"] == d and r["lap_number"] == n
        ]
        observations[key] = (v[:, 0], metrics["segment_s"], sector)
        if key in train:
            x, speed, _, _, _, t = samples.T
            # Half-second windows reduce quantization noise in finite differences.
            times = np.arange(t[0], t[-1] - 0.5, 0.05)
            acc = (np.interp(times + 0.5, t, speed) - np.interp(times, t, speed)) / 1.8
            peaks.append([-min(acc), max(acc)])
            turn_stations.append(
                [
                    x[(x > l) & (x < h)][speed[(x > l) & (x < h)].argmin()]
                    for l, h in [(885, 935), (935, 980)]
                ]
            )
    band = np.percentile([observations[k][0] for k in train], [10, 50, 90], axis=0)
    meta = {
        "anchor_m": anchor,
        "outside_s": float(np.median([observations[k][2] - observations[k][1] for k in train])),
        "peak_accel_percentiles": np.percentile(peaks, [10, 50, 90], axis=0).tolist(),
        "trough_m": np.median(turn_stations, axis=0).tolist(),
        "entry_mps": float(band[1, 0] / 3.6),
    }
    return meta, band, {k: v for k, v in observations.items() if k not in train}
