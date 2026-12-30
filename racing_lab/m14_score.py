"""Fixed matched dry race schedules. Export viewer traces only to local dist."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from .m1_source import ROOT
from .m12_score import models
from .m13_race import Circuit
from .m13_score import replay
from .m14_lane import LIMIT, LIMIT_IN, LIMIT_OUT, SERVICE, route
from .m14_race import PLANS, race

OUT = ROOT.parent / "docs/racing-lab/m14"


def write(name, rows):
    with (OUT / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def crossings(frames, summary, length):
    """Align both copies of a wrap pose to its interpolated timing plane."""
    for cross, _, _, _, _, end in summary:
        j = int(end)
        a, b = frames[j - 1], frames[j]
        fraction = (cross - a[0]) / (b[0] - a[0])
        if not 0 < fraction <= 1:
            raise ValueError("Timing plane outside replay segment")
        b[:11] = a[:11] + fraction * (b[:11] - a[:11])
        if j + 1 < len(frames):
            frames[j + 1] = b
            frames[j + 1, 1] -= length


def main():
    parser = argparse.ArgumentParser()
    for key in ["twelve", "seven", "six"]:
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    sim = Circuit()
    scores, visits, splits = [], [], []
    runs = {}
    for seed, actor in models(args.twelve, args.seven, args.six).items():
        for name, plan in PLANS.items():
            reason, f, g, summary = race(sim, actor["M12"], plan)
            if reason or not np.isfinite(f).all() or not np.all(np.diff(g, axis=1) > 0):
                raise ValueError((seed, name, reason, f[-1, :2]))
            crossings(f, summary, sim.length)
            laps = replay(f, g, summary)
            if seed == 42:
                runs[name] = laps
            stops = 0
            for i, lap in enumerate(laps):
                rows = np.asarray(lap["frames"])
                if lap["pit"]:
                    stops += 1
                    arrive = np.flatnonzero(rows[:, 12] == 3).item()
                    held = rows[arrive + 1, 0] - rows[arrive, 0]
                    lane = rows[(rows[:, 1] >= LIMIT_IN) & (rows[:, 1] <= LIMIT_OUT)]
                    if lane[:, 5].max() > LIMIT + 0.00001 or abs(held - SERVICE) > 0.00001:
                        raise ValueError("Limiter or service violation")
                    visits.append(
                        {
                            "seed": seed,
                            "plan": name,
                            "lap": i + 1,
                            "lane_s": round(lane[-1, 0] - lane[0, 0], 5),
                            "stationary_s": round(held, 5),
                            "peak_kmh": round(lane[:, 5].max() * 3.6, 4),
                            "in": "SMH"[int(rows[0, 11])],
                            "out": "SMH"[int(rows[-1, 11])],
                        }
                    )
                if seed == 42:
                    splits.append(
                        {
                            "plan": name,
                            "lap": i + 1,
                            "lap_s": round(g[i, -1] - g[i, 0], 6),
                            "total_s": round(g[i, -1], 6),
                            "start_tyre": "SMH"[int(rows[0, 11])],
                            "pit": int(lap["pit"]),
                            "end_wear": rows[-1, 9],
                            "fuel_kg": rows[-1, 10],
                        }
                    )
            if stops != len(plan) - 1 or f[:, 9].max() >= 1 or f[-1, 10] <= 0:
                raise ValueError((seed, name, stops, f[:, 9].max()))
            scores.append(
                {
                    "seed": seed,
                    "plan": name,
                    "stops": stops,
                    "total_s": round(g[-1, -1], 6),
                    "fuel_kg": round(f[-1, 10], 5),
                    "peak_wear": round(f[:, 9].max(), 6),
                }
            )
        print(seed, flush=True)
    s = sim.s
    road = np.column_stack((s, sim.table[:, 8:12]))[(s >= sim.gates[0]) & (s < sim.gates[-1])][::2]
    road = np.vstack([road, np.r_[sim.gates[-1], road[0, 1:]]])
    data = {
        "version": 10,
        "run": args.twelve.name,
        "seed": 42,
        "road": road.round(4).tolist(),
        "runs": runs,
        "lane": route(sim)[::4].round(6).tolist(),
    }
    (ROOT / "viewer/dist/m14.json").write_text(
        json.dumps(data, separators=(",", ":"), allow_nan=False)
    )
    write("results.csv", scores)
    write("visits.csv", visits)
    write("laps.csv", splits)


if __name__ == "__main__":
    main()
