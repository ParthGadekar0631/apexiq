"""Calibrate the M11 planner on the early VER/NOR development laps only."""

import argparse
import itertools
from pathlib import Path

import numpy as np

from .m1 import matched, write_csv
from .m1_quality import Stream, screen, utc
from .m1_source import DATA, DRIVERS, context, load
from .m2_calibration import TEST, TRAIN
from .m8_score import Replay, policies
from .m9_bands import FOLDERS, align
from .m10_design import cases
from .m10_telemetry import GRID
from .m10_track import Sector
from .m11_physics import configure
from .m11_replay import simulate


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


def metrics(trace, measured):
    v = np.interp(GRID, trace[:, 5], trace[:, 3] * 3.6)
    # Pedal is piecewise constant over the interval ending at each row.
    brake = (
        trace[np.minimum(len(trace) - 1, np.searchsorted(trace[:, 5], GRID, side="right")), 7]
        < -0.16
    )
    ref = measured[:, 1] >= 50
    row = {"mae_kmh": np.abs(v - measured[:, 0]).mean()}
    for name, lo, hi in [("t1", 550, 915), ("t4", 1800, 2140)]:
        zone = (GRID >= lo) & (GRID < hi)

        def onset(signal, zone=zone):
            selected = GRID[zone & signal]
            if not len(selected):
                raise ValueError("Missing brake zone")
            return int(selected[0])

        row[name + "_offset_m"] = onset(brake) - onset(ref)
        row[name + "_mae_kmh"] = np.abs(v - measured[:, 0])[zone].mean()
    return row


def fit(train, model):
    target = np.median(list(train.values()), axis=0)
    sim = Sector()
    neutral = {
        **cases(True)[0],
        "start": 1.0,
        "target": 1.0,
        "lateral_m": 0.0,
        "speed_delta_mps": 0.0,
    }
    rows = []
    for drag, lift, brake in itertools.product(
        (1.05, 1.3, 1.55, 1.8), (2.45, 2.85, 3.25), (0.72, 0.8, 0.88, 0.96)
    ):
        configure(sim, drag, lift, brake)
        trace, _, _, _, why = simulate(sim, neutral, model, "live")
        row = {"drag": drag, "lift": lift, "brake": brake, "failure": why}
        if not why:
            row.update(metrics(trace, target))
            row["loss"] = row["mae_kmh"] + sum(
                0.25 * row[k + "_mae_kmh"] + 0.08 * abs(row[k + "_offset_m"]) for k in ("t1", "t4")
            )
        rows.append(row)
    return sorted(rows, key=lambda r: r.get("loss", np.inf))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("v1", "seven", "six", "folder"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    train, test = traces(args.v1)
    model = policies(Replay(), args.seven, args.six)[21]
    rows = fit(train, model)
    print(rows[0])
    write_csv(args.folder / "fit.csv", rows)
    write_csv(args.folder / "bands.csv", bands(test))
