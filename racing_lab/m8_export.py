"""Export synchronized entry/live M7 and three M8 sensor modes locally."""

import argparse
import json
from pathlib import Path

import numpy as np

from .m1_source import ROOT
from .m5_export import export, frames
from .m8_design import MODES, cases
from .m8_replay import result, simulate
from .m8_report import read
from .m8_score import Replay, fingerprints, policies


def replay(run, expected):
    actual = result(run)
    for k, v in actual.items():
        if isinstance(v, str | bool) or v is None:
            matches = expected[k] == ("" if v is None else str(v))
        else:
            matches = abs(float(expected[k]) - v) < 6e-6
        if not matches:
            raise ValueError(f"Replay mismatch {k}")
    trace, times, log, dist, reason = run
    if not reason:
        rows = frames(trace, dist, times[-1])
        gates = times.tolist()
    else:
        rows = (
            np.column_stack(
                (np.arange(len(log)) * 0.01, trace[:-1, 5], trace[:-1, :5], trace[1:, 7], dist)
            )
            .round(7)
            .tolist()
        )
        gates = [0, *[t for t in times[1:] if 0 < t <= rows[-1][0]]]
    return {
        "frames": rows,
        "gates": gates,
        "grip": log.round(6).tolist(),
        "failure": f"{reason} at {rows[-1][1]:.2f} m" if reason else None,
    }


def comparison(folder, seven, six, four):
    lock = json.loads((folder / "lock.json").read_bytes())
    if (lock["run"], lock["parent"], lock["source"], lock["cases"]) != (
        folder.name,
        seven.name,
        fingerprints(),
        cases(),
    ):
        raise ValueError("M8 inputs changed")
    sim = Replay()
    group = policies(sim, seven, six)
    scores = read(folder)
    data = export(four, None)
    data.update(version=4, run=folder.name, runs=[])
    starts = cases()
    # First start per profile plus a disclosed regression where entry hold fails.
    for case in [starts[i - 1] for i in (3, 70, 2, 4, 1)]:
        kind = case["profile"]
        traces = {
            m: replay(simulate(sim, case, group[21], m), scores[case["case"], 21, m]) for m in MODES
        }
        data["runs"].append(
            {
                **case,
                "source": kind.title(),
                "seed": 21,
                "grip_scale": case["start"],
                "base": traces.pop("entry"),
                "variants": traces,
            }
        )
        print(kind, case["case"], flush=True)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "seven", "six", "four"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    data = comparison(args.folder, args.seven, args.six, args.four)
    dest = ROOT / "viewer/dist/m8.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, allow_nan=False, separators=(",", ":")), encoding="utf8")
