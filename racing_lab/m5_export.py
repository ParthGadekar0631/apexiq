"""Build a private, versioned replay from locked M4 checkpoints and M1 summaries."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
import shapely as geo

from .m1_source import ROOT, sha
from .m2_physics import State, Vehicle, step, swept
from .m2_track import DIGEST, ENTRY, EXIT
from .m3_env import Chicane
from .m3_evaluate import Controller
from .m4_design import DOC, scenarios, verify
from .m4_replay import Replay, bodies
from .policy import WEIGHTS_SHA, FrozenDQN, checked_bytes


def frames(trace, clearance, end):
    t = np.arange(len(trace)) * 0.01
    if end <= t[-2] or end > t[-1] + 1e-9:
        raise ValueError("Invalid finish time")
    trace = trace.copy()
    trace[-1, :6] = trace[-2, :6] + (trace[-1, :6] - trace[-2, :6]) * ((end - t[-2]) * 100)
    trace[-1, 5] = EXIT
    t[-1] = end
    # The state after each integration contains the command used during that step.
    pedal = np.r_[trace[1:, 7], trace[-1, 7]]
    return (
        np.column_stack((t, trace[:, 5], trace[:, :5], pedal, np.r_[clearance, clearance[-1]]))
        .round(7)
        .tolist()
    )


def attempt(sim, case, path, score):
    trace, times, speed, status = sim.trace(case, sim.model(path), 3 if path else 0)
    area = bodies(trace, sim.env.p)
    if status or not geo.covers(sim.road, area).all():
        raise ValueError("Invalid run")
    ix, distances = sim.tree.query_nearest(area, return_distance=True, all_matches=False)
    clearance = distances[np.argsort(ix[0])]
    expected = [
        float(score[k]) for k in ("turn1_s", "turn2_s", "seconds", "exit_kmh", "clearance_m")
    ]
    if score["valid"] != "True" or not np.allclose(
        [*times[1:], speed * 3.6, clearance.min()], expected, atol=6e-6, rtol=0
    ):
        raise ValueError("M4 score mismatch")
    return {"gates": times.tolist(), "frames": frames(trace, clearance, times[-1])}


def transfer(track, weights):
    env = Chicane(track=track, optimized=False)
    policy = Controller(env, dqn=FrozenDQN(checked_bytes(weights, WEIGHTS_SHA)))
    car = Vehicle()
    s = ENTRY
    state = State(*env.initial[:5])
    rows = []
    for i in range(3000):
        if i % 5 == 0:
            steer, pedal = policy(state, s)
        new = step(car, state, steer, pedal, 0.01)[0]
        area = swept(car, state, new)
        rows.append(
            [
                i * 0.01,
                s,
                state.x,
                state.y,
                state.yaw,
                state.speed,
                state.steer,
                pedal,
                track.allowed.boundary.distance(area),
            ]
        )
        if not track.allowed.covers(area):
            if round(s, 2) != 524.74:
                raise ValueError("Unexpected failure location")
            return {"frames": rows, "gates": [0]}
        s = track.project(np.array([new.x, new.y]), s)
        state = new
    raise ValueError("Expected the M3 boundary failure")


def export(folder, weights):
    paths = verify(folder)
    if json.loads((folder / "lock.json").read_bytes()) != json.loads(
        (DOC / "m4/lock.json").read_bytes()
    ):
        raise ValueError("Unknown M4 lock")
    sim = Replay()
    track = sim.env.track
    cases = sorted(scenarios(), key=lambda c: c["grip_scale"])
    with (DOC / "m4/scores.csv").open() as f:
        scores = {(int(r["case"]), r["policy"]): r for r in csv.DictReader(f)}
    runs = []
    for c in (cases[-1], cases[0], min(cases, key=lambda row: abs(row["grip_scale"] - 1))):

        def run(key, c=c):
            return attempt(sim, c, paths.get(key), scores[c["case"], key])

        runs.append(
            dict(**c, base=run("optimized"), early=run("0-84-25000"), late=run("0-84-250000"))
        )
    bands = DOC / "m1/bands.csv"
    measured = {}
    with bands.open() as f:
        for driver, s, metric, q1, median, q3 in csv.reader(list(f)[1:]):
            if metric in ("speed", "brake"):
                measured.setdefault(driver, {}).setdefault(metric, []).append(
                    list(map(float, (s, q1, median, q3)))
                )
    return {
        "version": 1,
        "run": folder.name,
        "geometry": DIGEST,
        "bandsHash": sha(bands.read_bytes()),
        "road": np.column_stack((track.stations, track.left, track.right)).round(6).tolist(),
        "gates": track.gates,
        "runs": runs,
        "derived": measured,
        "failure": transfer(track, weights) if weights else None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--weights", type=Path)
    args = parser.parse_args()
    payload = json.dumps(export(args.folder, args.weights), allow_nan=False, separators=(",", ":"))
    dest = ROOT / "viewer/dist/replay.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(payload, encoding="utf-8")
    print(dest, sha(payload.encode()))
