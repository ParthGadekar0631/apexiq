"""Paired M8 summaries. Positive gaps mean M8 took longer."""

import argparse
import csv
from pathlib import Path

import numpy as np

from .m1 import write_csv
from .m4_design import ALL_SEEDS
from .m8_design import MODES, PROFILES, cases


def read(folder):
    starts = cases()
    matrix = {}
    with (folder / "scores.csv").open() as f:
        for row in csv.DictReader(f):
            i, seed, mode = int(row["case"]), int(row["seed"]), row["mode"]
            key = i, seed, mode
            if (
                key in matrix
                or not 1 <= i <= len(starts)
                or seed not in ALL_SEEDS
                or mode not in MODES
            ):
                raise ValueError("Unexpected or duplicate key")
            for k, v in starts[i - 1].items():
                if type(v)(row[k]) != (round(v, 5) if isinstance(v, float) else v):
                    raise ValueError("Unpaired start")
            if row["valid"] == "True":
                if (
                    not 0 < float(row["seconds"]) <= 30
                    or not float(row["clearance_m"]) >= 0
                    or row["reason"]
                ):
                    raise ValueError("Invalid result")
            elif row["valid"] != "False" or row["seconds"] or not row["reason"]:
                raise ValueError("Missing outcome")
            matrix[key] = row
    if len(matrix) != len(starts) * len(ALL_SEEDS) * len(MODES):
        raise ValueError("Incomplete scores")
    return matrix


def interval(delta):
    # Sample whole starts, including all five seeds, preserving missing pairs.
    rng = np.random.default_rng(81003)
    medians = []
    for _ in range(20):
        ix = rng.integers(0, len(delta), (250, len(delta)))
        medians.extend(np.nanmedian(delta[ix], axis=(1, 2)))
    return np.nanpercentile(medians, [2.5, 97.5])


def summarize(matrix):
    rows = []
    for profile in ("all", "changing", *PROFILES):
        ids = [
            c["case"]
            for c in cases()
            if profile in ("all", c["profile"])
            or (profile == "changing" and c["profile"] != "constant")
        ]

        def values(mode, k, ids=ids):
            return np.array(
                [[float(matrix[i, s, mode][k] or np.nan) for s in ALL_SEEDS] for i in ids]
            )

        for mode in MODES:
            t = values(mode, "seconds")
            ok = np.isfinite(t)
            row = {
                "profile": profile,
                "mode": mode,
                "n": t.size,
                "invalid": int((~ok).sum()),
                "min_m": np.min(values(mode, "clearance_m")[ok]) if ok.any() else None,
            }
            for k in ("mae", "window_mae", "used_mae", "missing", "updates"):
                row[k] = np.nanmean(values(mode, k))
            for ref in ("entry", "live"):
                delta = 1000 * (t - values(ref, "seconds"))
                pairs = int(np.isfinite(delta).sum())
                row[ref + "_pairs"] = pairs
                row[ref + "_gap_ms"] = np.nanmedian(delta) if pairs else None
                lo, hi = interval(delta) if pairs and mode != ref else (None, None)
                row[ref + "_lo_ms"], row[ref + "_hi_ms"] = lo, hi
            rows.append(row)
    return rows


def decision(rows):
    by = {(r["profile"], r["mode"]): r for r in rows}
    a = by["all", "noisy"]
    gain = by["changing", "entry"]["window_mae"] - by["changing", "noisy"]["window_mae"]
    passed = (
        a["invalid"] == 0 and gain > 0 and a["live_gap_ms"] is not None and a["live_gap_ms"] < 100
    )
    return {
        "invalid": a["invalid"],
        "changing_mae_reduction": gain,
        "live_gap_ms": a["live_gap_ms"],
        "passed": bool(passed),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    rows = summarize(read(folder))
    write_csv(folder / "summary.csv", rows)
    write_csv(folder / "decision.csv", [decision(rows)])
