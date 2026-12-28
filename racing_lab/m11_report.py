"""Matched M10 and M11 evaluation plus per-lap withheld comparison."""

import argparse
import json
from pathlib import Path

import numpy as np

from .m1 import write_csv
from .m4_design import DOC
from .m10_report import read
from .m11_fit import metrics, traces
from .m11_replay import MODES


def summarize(folder):
    old = read(DOC / "m10")
    new = read(folder, MODES)
    rows = []
    for group in ("all", "constant", "early", "curva", "drying", "drop", "patch"):
        for mode in ("m10", *MODES):
            source = old if mode == "m10" else new
            key = "noisy" if mode == "m10" else mode
            runs = [
                r for (_, m, _), r in source.items() if m == key and group in ("all", r["group"])
            ]
            valid = [r for r in runs if r["valid"] == "True"]
            row = {"group": group, "mode": mode, "n": len(runs), "finished": len(valid)}
            for name, fn in (
                ("curva_mae", np.mean),
                ("fast_mae", np.mean),
                ("roggia_mae", np.mean),
                ("clearance_m", np.min),
                ("seconds", np.median),
            ):
                values = [float(r[name]) for r in valid if r[name]]
                row[name] = fn(values) if values else None
            rows.append(row)
    return rows


def validation(replay, test):
    rows = []
    for run in replay["runs"]:
        for mode in ("m10", "noisy"):
            frames = np.array(run["variants"][mode]["frames"])
            trace = frames[:, [2, 3, 4, 5, 6, 1, 6, 7]]
            # Viewer stores the upcoming command. Metrics take the completed step.
            trace[1:, 7] = frames[:-1, 7]
            trace[0, 7] = 0.0
            for (driver, lap), measurement in test.items():
                rows.append(
                    {
                        "case": run["case"],
                        "seed": run["seed"],
                        "driver": driver,
                        "lap": lap,
                        "version": "m10" if mode == "m10" else "m11",
                        **metrics(trace, measurement),
                    }
                )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("folder", "v1", "replay"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    data = json.loads(args.replay.read_bytes())
    if data["run"] != args.folder.name or data["version"] != 7:
        raise ValueError("Mismatched replay")
    rows = validation(data, traces(args.v1)[1])
    write_csv(args.folder / "summary.csv", summarize(args.folder))
    write_csv(args.folder / "validation.csv", rows)
