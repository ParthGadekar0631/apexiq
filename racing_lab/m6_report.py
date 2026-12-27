"""Descriptive paired results, keeping failed starts in their own counts."""

import argparse
import csv
from pathlib import Path

import numpy as np

from .m1 import write_csv
from .m4_design import ALL_SEEDS
from .m6_design import split


def describe(folder):
    cases = split()[1]
    labels = ("old25", "old250", "new25", "selected")
    ids = {"optimized"} | {f"{label}-{seed}" for label in labels for seed in ALL_SEEDS}
    matrix = {}
    with (folder / "scores.csv").open() as stream:
        for r in csv.DictReader(stream):
            key = (r["policy"], int(r["case"]))
            if key in matrix or key[0] not in ids or not 1 <= key[1] <= len(cases):
                raise ValueError("Unexpected or duplicate score")
            if any(float(r[k]) != v for k, v in cases[key[1] - 1].items()):
                raise ValueError("Unpaired scenario")
            if r["valid"] == "True":
                t, d = float(r["seconds"]), float(r["clearance_m"])
                if not 0 < t <= 30 or not 0 <= d < np.inf:
                    raise ValueError("Invalid result")
                matrix[key] = (t, d)
            elif r["valid"] == "False" and r["reason"] and not r["seconds"]:
                matrix[key] = (np.nan, np.nan)
            else:
                raise ValueError("Missing outcome")
    if len(matrix) != len(ids) * len(cases):
        raise ValueError("Missing cases")

    def values(label):
        return np.array(
            [
                [
                    matrix["optimized" if label == "optimized" else f"{label}-{s}", c["case"]]
                    for c in cases
                ]
                for s in ALL_SEEDS
            ]
        )

    rows = []
    for a, b in [
        ("selected", "optimized"),
        ("selected", "old25"),
        ("selected", "old250"),
        ("selected", "new25"),
        ("new25", "old25"),
        ("new25", "optimized"),
        ("old25", "optimized"),
        ("old250", "optimized"),
    ]:
        x, y = values(a), values(b)
        delta = (x[:, :, 0] - y[:, :, 0]) * 1000
        valid = np.isfinite(delta)
        rows.append(
            {
                "candidate": a,
                "reference": b,
                "attempts": delta.size,
                "candidate_invalid": int(np.isnan(x[:, :, 0]).sum()),
                "reference_invalid": int(np.isnan(y[:, :, 0]).sum()),
                "pairs": int(valid.sum()),
                "wins": int((delta < 0).sum()),
                "valid_pair_median_ms": np.median(delta[valid]) if valid.any() else None,
                "candidate_min_m": np.nanmin(x[:, :, 1]) if valid.any() else None,
                "reference_min_m": np.nanmin(y[:, :, 1]) if valid.any() else None,
            }
        )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    write_csv(folder / "descriptive.csv", describe(folder))
