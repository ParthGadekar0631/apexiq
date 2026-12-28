"""Build an offline M11 replay and verify each trace against reserved scores."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from .m1_source import ROOT, sha
from .m2_track import DIGEST
from .m4_design import DOC
from .m8_score import Replay, policies
from .m10_design import cases
from .m10_export import replay
from .m10_replay import simulate as legacy
from .m10_report import CONTROLS, read
from .m10_track import Sector
from .m11_physics import RELAXATION_M, STIFFNESS
from .m11_replay import MODES, simulate
from .m11_score import lock, sector


def dynamics(frames, p):
    slip = 0.0
    previous = None
    for row in frames:
        if previous is not None:
            angle = (previous[6] + row[6]) / 2
            goal = np.arctan(np.tan(angle) * previous[5] ** 2 / (p[1] * STIFFNESS))
            slip += (goal - slip) * (
                1 - np.exp(-previous[5] * (row[0] - previous[0]) / RELAXATION_M)
            )
        q = 0.5 * p[7] * row[5] ** 2
        row.extend(
            [
                round(float(np.degrees(slip)), 3),
                round(q * p[6]),
                round(q * (p[5] + 0.016 * p[6] ** 2)),
            ]
        )
        previous = row


def comparison(folder, seven, six):
    if json.loads((folder / "lock.json").read_bytes()) != {"run": folder.name, **lock(seven)}:
        raise ValueError("Changed evaluation inputs")
    sim = sector()
    old = Sector()
    baseline = read(DOC / "m10")
    scores = read(folder, MODES)
    model = policies(Replay(), seven, six)[21]
    runs = []
    for case in cases()[:6]:
        variants = {
            "m10": replay(
                legacy(old, case, model, "noisy"), case, baseline[case["case"], "noisy", 21]
            )
        }
        for mode in MODES:
            expected = scores[case["case"], mode, 0 if mode in CONTROLS else 21]
            variants[mode] = replay(simulate(sim, case, model, mode), case, expected)
            dynamics(variants[mode]["frames"], sim.p)
        runs.append(
            {
                **case,
                "source": case["group"].title(),
                "seed": 21,
                "grip_scale": case["start"],
                "base": variants.pop("aware"),
                "variants": variants,
            }
        )
    bands = DOC / "m11" / "bands.csv"
    derived = {}
    with bands.open() as f:
        for r in csv.DictReader(f):
            derived.setdefault(r["driver"], {}).setdefault(r["metric"], []).append(
                [float(r[k]) for k in ("distance_m", "q1", "median", "q3")]
            )
    track = sim.track
    return {
        "version": 7,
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
    dest = ROOT / "viewer/dist/m11.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, allow_nan=False, separators=(",", ":")), encoding="utf8")
    print(dest, sha(dest.read_bytes()))
