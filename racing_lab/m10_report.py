"""Score transfer with explicit failure counts and paired split times."""

import argparse
import csv
import itertools
from pathlib import Path

import numpy as np

from .m1 import write_csv
from .m4_design import ALL_SEEDS
from .m8_report import interval
from .m10_design import MODES, cases

CONTROLS = ("aware",)


def read(folder):
    starts = {c["case"]: c for c in cases()}
    matrix = {}
    with (folder / "scores.csv").open() as f:
        for row in csv.DictReader(f):
            i, mode, seed = int(row["case"]), row["mode"], int(row["seed"])
            key = i, mode, seed
            if (
                key in matrix
                or i not in starts
                or mode not in MODES
                or seed not in ((0,) if mode in CONTROLS else ALL_SEEDS)
            ):
                raise ValueError("Unexpected or duplicate result")
            if any(type(v)(row[k]) != v for k, v in starts[i].items()):
                raise ValueError("Start mismatch")
            if row["valid"] == "True":
                t = [
                    float(row[k])
                    for k in ("t1_s", "t2_s", "join_s", "curva_s", "t4_s", "t5_s", "seconds")
                ]
                if (
                    not (
                        0 < t[0]
                        and all(a < b for a, b in itertools.pairwise(t))
                        and t[-1] <= 60
                    )
                    or row["reason"]
                    or not float(row["clearance_m"]) >= 0
                ):
                    raise ValueError("Invalid finish")
            elif (
                row["valid"] != "False"
                or row["seconds"]
                or not row["reason"]
                or not row["failure_m"]
            ):
                raise ValueError("Missing outcome")
            matrix[key] = row
    expected = len(starts) * (len(CONTROLS) + (len(MODES) - len(CONTROLS)) * len(ALL_SEEDS))
    if len(matrix) != expected:
        raise ValueError("Missing pairs")
    return matrix


def summarize(matrix):
    report = []
    for group in ("all", "changing", "constant", "curva", "drop", "patch", "drying", "early"):
        ids = [
            r["case"]
            for r in cases()
            if group in ("all", r["group"]) or (group == "changing" and r["group"] != "constant")
        ]

        def values(mode, key, ids=ids):
            seeds = (0,) if mode in CONTROLS else ALL_SEEDS
            return np.array(
                [[float(matrix[i, mode, s][key] or np.nan) for s in seeds] for i in ids]
            )

        for mode in MODES:
            t = values(mode, "seconds")
            ok = np.isfinite(t)
            curva = values(mode, "curva_s")
            row = {
                "group": group,
                "mode": mode,
                "n": t.size,
                "invalid": int((~ok).sum()),
                "min_extra_m": np.min(values(mode, "clearance_m")[ok]) if ok.any() else None,
                "median_s": np.nanmedian(t) if ok.any() else None,
            }
            for key in ("fast_mae", "curva_mae", "curva_hold", "roggia_mae", "roggia_hold"):
                arr = values(mode, key)
                row[key] = np.nanmean(arr) if np.isfinite(arr).any() else None
            for ref in ("m8", "aware", "live"):
                if ref == "live" and mode in CONTROLS:
                    continue
                delta = (values(ref, "seconds") - t) * 1000
                split = (values(ref, "curva_s") - curva) * 1000
                keep = np.isfinite(delta)
                row[ref + "_pairs"] = int(keep.sum())
                row[ref + "_wins"] = int((delta > 0).sum())
                row[ref + "_saved_ms"] = np.median(delta[keep]) if keep.any() else None
                if ref == "aware" and keep.any():
                    row["curva_saved_ms"] = np.median(split[keep])
                    row["after_curva_saved_ms"] = np.median((delta - split)[keep])
                    row["lower_ms"], row["upper_ms"] = interval(delta)
            report.append(row)
    return report


def decision(rows):
    d = {(r["group"], r["mode"]): r for r in rows}
    full = d["all", "noisy"]
    baseline = d["all", "m8"]
    return {
        "valid": full["n"] - full["invalid"],
        "n": full["n"],
        "saved_ms": full["m8_saved_ms"],
        "passed": bool(
            full["invalid"] == 0
            and full["m8_pairs"] == full["n"]
            and full["curva_mae"] < baseline["curva_mae"]
            and full["fast_mae"] < baseline["fast_mae"]
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    rows = summarize(read(folder))
    write_csv(folder / "summary.csv", rows)
    write_csv(folder / "decision.csv", [decision(rows)])
