"""Build an offline M10 replay and verify each trace against reserved scores."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from .m1_source import ROOT, sha
from .m2_track import DIGEST
from .m5_export import frames
from .m8_score import Replay, policies
from .m10_design import MODES, cases
from .m10_replay import result, simulate
from .m10_report import CONTROLS, read
from .m10_score import lock
from .m10_track import EXIT, Sector


def replay(run, case, expected):
    for key, v in result(run, case).items():
        if isinstance(v, str | bool) or v is None:
            matches = expected[key] == ("" if v is None else str(v))
        else:
            matches = abs(float(expected[key]) - v) < 6e-6
        if not matches:
            raise ValueError(f"Replay mismatch {key}")
    trace, times, log, dist, reason = run
    if reason:
        raise ValueError("Cannot render failed attempts as finishes")
    rows = frames(trace, dist, times[-1])
    # M5 fixes its own last station at 1,200 m. Restore the physical M10 exit.
    rows[-1][1] = EXIT
    return {"frames": rows, "gates": times.tolist(), "grip": log.round(6).tolist()}


def comparison(folder, seven, six):
    if json.loads((folder / "lock.json").read_bytes()) != {"run": folder.name, **lock(seven)}:
        raise ValueError("Changed evaluation inputs")
    sim = Sector()
    scores = read(folder)
    model = policies(Replay(), seven, six)[21]
    runs = []
    for case in cases()[:6]:
        variants = {}
        for mode in MODES:
            expected = scores[case["case"], mode, 0 if mode in CONTROLS else 21]
            variants[mode] = replay(simulate(sim, case, model, mode), case, expected)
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
    bands = folder / "bands.csv"
    derived = {}
    with bands.open() as f:
        for r in csv.DictReader(f):
            derived.setdefault(r["driver"], {}).setdefault(r["metric"], []).append(
                [float(r[k]) for k in ("distance_m", "q1", "median", "q3")]
            )
    track = sim.track
    return {
        "version": 6,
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
    dest = ROOT / "viewer/dist/m10.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, allow_nan=False, separators=(",", ":")), encoding="utf8")
    print(dest, sha(dest.read_bytes()))
