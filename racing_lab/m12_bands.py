"""Display the same held-out laps as M11 through Lesmo 2."""

import argparse
from pathlib import Path

import numpy as np

from .m1 import matched, write_csv
from .m1_quality import Stream, screen, utc
from .m1_source import DATA, DRIVERS, context, load
from .m2_calibration import TEST, TRAIN
from .m9_bands import FOLDERS, align

GRID = np.arange(450, 3151, 10)


def traces(v1):
    ctx = context(v1)
    feeds = {d: load(DATA / name, d) for d, name in FOLDERS.items()}
    laps = matched({d: screen(ctx, streams, d) for d, streams in feeds.items()}, 2)
    if laps != list(TRAIN + TEST):
        raise ValueError("Changed lap split")
    train, test = {}, {}
    for d, name in DRIVERS.items():
        car = Stream(feeds[d]["car_data"])
        starts = {
            r["lap_number"]: utc(r["date_start"])
            for r in ctx["laps"]
            if r["driver_number"] == d and r["date_start"]
        }
        for lap in laps:
            a, b = starts[lap], starts[lap + 1]
            pool = train if d in (1, 4) and lap in TRAIN else test
            pool[name, lap] = align(car.window(a, b, True), a, b, GRID)
    return train, test


def bands(test):
    rows = []
    for name in DRIVERS.values():
        series = [t for (d, _), t in test.items() if d == name]
        q = np.percentile(series, [25, 50, 75], axis=0, method="nearest")
        for i, s in enumerate(GRID):
            for j, key in enumerate(("speed", "brake")):
                rows.append(
                    {
                        "driver": name,
                        "distance_m": s,
                        "metric": key,
                        "q1": q[0, i, j],
                        "median": q[1, i, j],
                        "q3": q[2, i, j],
                    }
                )
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("v1", "folder"):
        p.add_argument(k, type=Path)
    args = p.parse_args()
    write_csv(args.folder / "bands.csv", bands(traces(args.v1)[1]))
