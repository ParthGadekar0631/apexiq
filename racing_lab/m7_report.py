"""Reconstruct paired M7 decisions from the recorded scores, preserving failures."""

import argparse
import csv
from pathlib import Path

import numpy as np

from .m1 import write_csv
from .m4_design import ALL_SEEDS
from .m4_summary import bootstrap
from .m7_design import cases

LABELS = ("optimized", "aware", "m6", "taper", "m7")


def read(folder):
    groups = cases()[1]
    starts = {(g, c["case"]): c for g, rows in groups.items() for c in rows}
    expected = set(LABELS[:2]) | {f"{k}-{s}" for k in LABELS[2:] for s in ALL_SEEDS}
    matrix = {}
    with (folder / "scores.csv").open() as f:
        for r in csv.DictReader(f):
            start = r["group"], int(r["case"])
            key = (*start, r["policy"])
            if start not in starts or r["policy"] not in expected or key in matrix:
                raise ValueError("Unexpected or duplicate score")
            if any(float(r[k]) != v for k, v in starts[start].items()):
                raise ValueError("Unpaired start")
            if r["valid"] == "True":
                t, d = float(r["seconds"]), float(r["clearance_m"])
                if not (
                    0 < float(r["turn1_s"]) < float(r["turn2_s"]) < t <= 30 and 0 <= d < np.inf
                ):
                    raise ValueError("Invalid result")
                matrix[key] = (t, d)
            elif r["valid"] == "False" and not r["seconds"] and r["reason"]:
                matrix[key] = (np.nan, np.nan)
            else:
                raise ValueError("Missing outcome")
    if len(matrix) != len(starts) * len(expected):
        raise ValueError("Incomplete scores")
    return {
        group: {
            k: np.array(
                [
                    [matrix[group, c["case"], k if k in LABELS[:2] else f"{k}-{s}"] for c in rows]
                    for s in ALL_SEEDS
                ]
            )
            for k in LABELS
        }
        for group, rows in groups.items()
    }


def summarize(matrix):
    report = []
    for group, models in matrix.items():
        baseline = models["optimized"][:, :, 0]
        for label, values in models.items():
            times, dist = values[:, :, 0], values[:, :, 1]
            gains = (baseline - times) * 1000
            mask = np.isfinite(gains)
            low, high = bootstrap(gains) if mask.all() and group != "regression" else (None, None)
            report.append(
                {
                    "group": group,
                    "policy": label,
                    "pairs": times.size,
                    "invalid": int(np.isnan(times).sum()),
                    "wins": int((gains > 0).sum()),
                    "min_extra_m": np.nanmin(dist) if mask.any() else None,
                    "median_saved_ms": np.nanmedian(gains) if mask.any() else None,
                    "seed_median_ms": np.median(np.median(gains, axis=1)) if mask.all() else None,
                    "lower_ms": low,
                    "upper_ms": high,
                }
            )
    return report


def decision(matrix, report):
    uniform = matrix["uniform"]
    t0, t6, t7 = [uniform[k][:, :, 0] for k in ("optimized", "m6", "m7")]
    common = np.isfinite(t0 + t6 + t7)
    old = np.median((t0 - t6)[common]) if common.any() else 0
    ratio = np.median((t0 - t7)[common]) / old if old > 0 else None
    reliable = all(
        np.isfinite(g["m7"]).all() and (g["m7"][:, :, 1] > 0).all() for g in matrix.values()
    )
    fast = all(
        r["lower_ms"] is not None and r["lower_ms"] > 0
        for r in report
        if r["policy"] == "m7" and r["group"] != "regression"
    )
    return {
        "common": int(common.sum()),
        "retained": ratio,
        "reliable": bool(reliable),
        "pace": bool(fast),
        "passed": bool(reliable and fast and ratio is not None and ratio >= 0.8),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    matrix = read(folder)
    report = summarize(matrix)
    write_csv(folder / "summary.csv", report)
    write_csv(folder / "decision.csv", [decision(matrix, report)])
