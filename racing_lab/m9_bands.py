"""Derive display-only distance bands from M1's matched race laps."""

import argparse
from pathlib import Path

import numpy as np

from .m1 import matched, write_csv
from .m1_quality import LENGTH, Stream, screen, utc
from .m1_source import DATA, DRIVERS, context, load
from .m9_track import ENTRY, EXIT

FOLDERS = {
    1: "20261224T064932.494610Z-1",
    4: "20261224T065011.204849Z-4",
    81: "20261224T065017.459562Z-81",
}
GRID = np.arange(int(ENTRY), int(EXIT) + 1, 10)


def align(rows, a, b, grid=GRID):
    times = np.array([utc(r["date"]) - a for r in rows])
    speed = np.array([r["speed"] for r in rows], dtype=float)
    t = np.unique(np.r_[0, times[(times > 0) & (times < b - a)], b - a])
    if (
        times[0] > 0
        or times[-1] < b - a
        or np.diff(times).max() > 1
        or not np.all((speed > 0) & (speed <= 400))
    ):
        raise ValueError("Bad car coverage")
    v = np.interp(t, times, speed)
    m = np.r_[0, np.cumsum(np.diff(t) * (v[:-1] + v[1:]) / 7.2)]
    if abs(m[-1] - LENGTH) > 0.02 * LENGTH:
        raise ValueError("Distance mismatch")
    m *= LENGTH / m[-1]
    stations = np.interp(times, t, m)
    nearest = np.abs(stations[:, None] - grid).argmin(axis=0)
    brake = np.array([rows[i]["brake"] for i in nearest])
    if not np.isin(brake, [0, 100]).all():
        raise ValueError("Unsupported brake value")
    return np.column_stack((np.interp(grid, m, v), brake))


def bands(v1, grid=GRID):
    ctx = context(v1)
    feeds = {d: load(DATA / name, d) for d, name in FOLDERS.items()}
    laps = matched({d: screen(ctx, streams, d) for d, streams in feeds.items()}, 2)
    if laps != [10, 11, 12, 15, 16, 17, 19, 21, 25, 27, 29]:
        raise ValueError("Unexpected lap selection")
    out = []
    for d, name in DRIVERS.items():
        car = Stream(feeds[d]["car_data"])
        starts = {
            r["lap_number"]: utc(r["date_start"])
            for r in ctx["laps"]
            if r["driver_number"] == d and r["date_start"]
        }
        traces = []
        for n in laps:
            a, b = starts[n], starts[n + 1]
            traces.append(align(car.window(a, b, True), a, b, grid))
        q = np.percentile(traces, [25, 50, 75], axis=0, method="nearest")
        for i, s in enumerate(grid):
            for j, key in enumerate(("speed", "brake")):
                out.append(
                    {
                        "driver": name,
                        "distance_m": s,
                        "metric": key,
                        "q1": q[0, i, j],
                        "median": q[1, i, j],
                        "q3": q[2, i, j],
                    }
                )
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("v1", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    write_csv(args.folder / "bands.csv", bands(args.v1))
