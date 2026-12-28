"""Matched dry stint comparisons. Export only derived tables to version control."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from .m1_source import ROOT
from .m12_score import models
from .m13_race import LOSS, Circuit, race

PLANS = {"Stay out": 0, "Early": 6, "Wear rule": -1, "Late": 14}
OUT = ROOT.parent / "docs/racing-lab/m13"


def replay(frames, times, rows):
    laps = []
    start = 0
    for gates, (_, _, _, _, pit, last) in zip(times, rows, strict=True):
        end = int(last) + 1
        f = frames[start:end].copy()
        # Snap timestamps to the interpolated timing plane at each end (<10 ms).
        f[0, 0], f[-1, 0] = gates[0], gates[-1]
        f[:, 0] -= gates[0]
        laps.append(
            {"frames": f.round(5).tolist(), "gates": gates.round(6).tolist(), "pit": bool(pit)}
        )
        start = end
    return laps


def write(name, records):
    with (OUT / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def main():
    parser = argparse.ArgumentParser()
    for key in ["twelve", "seven", "six"]:
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    actors = models(args.twelve, args.seven, args.six)
    sim = Circuit()
    runs = {}
    results = []
    splits = []
    for seed, actor in actors.items():
        for road in (25.0, 35.0, 45.0):
            for name, plan in PLANS.items():
                reason, frames, times, rows = race(sim, actor["M12"], plan, road=road)
                if reason:
                    raise RuntimeError((seed, road, name, reason, frames[-1, :2]))
                cross, temp, wear, fuel, stop, _index = rows.T
                if not (np.all(np.diff(times, axis=1) > 0) and np.isfinite(frames).all()):
                    raise ValueError("Broken run")
                if not plan:
                    baseline = cross[-1]
                gain = baseline - cross[-1]
                results.append(
                    {
                        "seed": seed,
                        "road_c": road,
                        "plan": name,
                        "stop_after": int(stop.argmax() + 1) if stop.any() else "",
                        "total_s": round(cross[-1], 6),
                        "saved_s": round(gain, 6),
                        "break_even_loss_s": round(gain + LOSS, 6) if stop.any() else "",
                        "fuel_left_kg": round(fuel[-1], 5),
                        "peak_c": round(frames[:, 8].max(), 4),
                        "peak_wear": round(wear.max(), 5),
                    }
                )
                if seed == 42 and road == 35:
                    runs[name] = replay(frames, times, rows)
                    for i, row in enumerate(rows):
                        splits.append(
                            {
                                "plan": name,
                                "lap": i + 1,
                                "driving_s": round(cross[i] - times[i, 0], 6),
                                "cross_s": round(cross[i], 6),
                                "loss_after_s": LOSS * stop[i],
                                "tread_c": round(temp[i], 5),
                                "wear": round(wear[i], 6),
                                "fuel_kg": round(fuel[i], 6),
                            }
                        )
        print("Completed seed", seed, flush=True)
    s = sim.s
    road = np.column_stack((s, sim.table[:, 8:12]))[(s >= sim.gates[0]) & (s < sim.gates[-1])][::2]
    road = np.vstack([road, np.r_[sim.gates[-1], road[0, 1:]]])
    data = {
        "version": 9,
        "run": args.twelve.name,
        "loss": LOSS,
        "seed": 42,
        "road": road.round(4).tolist(),
        "runs": runs,
    }
    (ROOT / "viewer/dist/m13.json").write_text(
        json.dumps(data, separators=(",", ":"), allow_nan=False)
    )
    write("results.csv", results)
    write("laps.csv", splits)


if __name__ == "__main__":
    main()
