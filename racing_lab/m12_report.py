"""Compare paired finishes and account for thermal cost at the finish."""

import argparse
import csv
from pathlib import Path

import numpy as np

from .m1 import write_csv
from .m4_design import ALL_SEEDS
from .m8_report import interval
from .m12_tyre import cases


def read(folder):
    starts = {c["case"]: c for c in cases(12003, 60)}
    expected = {(i, s, name) for i in starts for s in ALL_SEEDS for name in ("M11", "M12")}
    data = {}
    with (folder / "scores.csv").open() as f:
        for row in csv.DictReader(f):
            key = int(row["case"]), int(row["seed"]), row["policy"]
            if (
                key not in expected
                or key in data
                or any(type(v)(row[k]) != v for k, v in starts[key[0]].items())
            ):
                raise ValueError("Invalid start or duplicate pair")
            if row["reason"]:
                if row["seconds"] or not row["failure_m"]:
                    raise ValueError("Invalid failure")
            elif not (
                0
                < float(row["join_s"])
                < float(row["t6_s"])
                < float(row["t7_s"])
                < float(row["seconds"])
                <= 60
                and float(row["clearance_m"]) >= 0
                and float(row["wear_pp"]) >= 0
            ):
                raise ValueError("Invalid finish")
            data[key] = row
    if data.keys() != expected:
        raise ValueError("Incomplete comparison")
    return data


def summary(data):
    rows = []
    starts = list(cases(12003, 60))
    for group in ["all", *[c["group"] for c in starts[:6]], *ALL_SEEDS]:
        ids = [c["case"] for c in starts if group in ("all", c["group"]) or isinstance(group, int)]
        seeds = [group] if isinstance(group, int) else ALL_SEEDS

        def values(name, key, ids=ids, seeds=seeds):
            return np.array([[float(data[i, s, name][key] or np.nan) for s in seeds] for i in ids])

        old, new = values("M11", "seconds"), values("M12", "seconds")
        paired = np.isfinite(old + new)
        gap = (old - new) * 1000
        lesmo = gap - (values("M11", "join_s") - values("M12", "join_s")) * 1000
        row = {
            "group": group,
            "attempts": old.size,
            "pairs": int(paired.sum()),
            "wins": int((gap > 0).sum()),
        }
        for name, t in [("M11", old), ("M12", new)]:
            row[name + "_valid"] = int(np.isfinite(t).sum())
            row[name + "_min_clearance_m"] = values(name, "clearance_m").min()
            for key in ("seconds", "end_c", "peak_c", "wear_pp", "exit_kmh"):
                row[name + "_" + key] = (
                    np.median(values(name, key)[paired]) if paired.any() else None
                )
        if paired.any():
            ticks = np.ceil(100 * old) - np.ceil(100 * new)
            row["tick_wins"] = int((ticks > 0).sum())
            row["tick_ties"] = int((ticks == 0).sum())
            row["tick_saved_ms"] = 10 * np.nanmedian(ticks)
            row["saved_ms"] = np.nanmedian(gap)
            row["after_2400_ms"] = np.nanmedian(lesmo)
            row["low_ms"], row["high_ms"] = interval(gap)
        rows.append(row)
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    folder = p.parse_args().folder
    write_csv(folder / "summary.csv", summary(read(folder)))
