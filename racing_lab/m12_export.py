"""Regenerate matched starts and check them against locked evaluation scores."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from .m1_source import ROOT, sha
from .m2_track import DIGEST
from .m5_export import frames
from .m11_export import dynamics
from .m12_replay import simulate
from .m12_report import read
from .m12_score import models, result, sector
from .m12_track import EXIT
from .m12_tyre import cases


def attempt(sim, case, model, expected):
    run = simulate(sim, case, model)
    trace, times, log, dist, reason = run
    if reason or expected["reason"]:
        raise ValueError("Replay requires two valid finishes")
    for k, v in result(run).items():
        if v is not None and k != "reason" and not abs(float(expected[k]) - v) < 6e-6:
            raise ValueError(f"Replay mismatch {k}")
    rows = frames(trace, dist, times[-1])
    rows[-1][1] = EXIT
    dynamics(rows, sim.p)
    return {"frames": rows, "gates": times.tolist(), "grip": log.round(6).tolist()}


def comparison(folder, seven, six):
    sim = sector()
    scores = read(folder)
    group = models(folder, seven, six)
    runs = []
    for case in cases(12003, 6):
        for seed, pair in group.items():
            variants = {
                name: attempt(sim, case, model, scores[case["case"], seed, name])
                for name, model in pair.items()
            }
            runs.append(
                {
                    **case,
                    "source": case["group"].title(),
                    "seed": seed,
                    "grip_scale": case["start"],
                    "base": variants["M11"],
                    "variants": {"noisy": variants["M12"]},
                }
            )
    bands = folder / "bands.csv"
    derived = {}
    with bands.open() as f:
        for r in csv.DictReader(f):
            derived.setdefault(r["driver"], {}).setdefault(r["metric"], []).append(
                [float(r[k]) for k in ("distance_m", "q1", "median", "q3")]
            )
    track = sim.track
    return {
        "version": 8,
        "run": folder.name,
        "geometry": DIGEST,
        "bandsHash": sha(bands.read_bytes()),
        "road": np.column_stack((track.stations, track.left, track.right)).round(6).tolist(),
        "gates": sim.gates.tolist(),
        "runs": runs,
        "derived": derived,
        "failure": None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "seven", "six"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    data = comparison(args.folder, args.seven, args.six)
    dest = ROOT / "viewer/dist/m12.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, allow_nan=False, separators=(",", ":")), encoding="utf8")
    print(dest, sha(dest.read_bytes()))
