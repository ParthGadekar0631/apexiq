"""Add selected M6 policies to M5 with independent, original M2 verification."""

import argparse
import csv
import json
from dataclasses import replace
from math import cos, sin
from pathlib import Path
from unittest.mock import patch

import numpy as np
import shapely as geo

from . import m2_run
from .m1_source import ROOT, sha
from .m2_physics import State, Vehicle
from .m3_evaluate import Controller
from .m4_design import verify
from .m4_replay import Replay, bodies
from .m5_export import attempt, export
from .m6_design import split
from .m6_score import selections


def original(sim, case, path):
    env = sim.env

    def shifted(x, y, yaw, v):
        shift = case["lateral_m"]
        return State(x - shift * sin(yaw), y + shift * cos(yaw), yaw, v)

    car = Vehicle()
    with patch.object(m2_run, "State", shifted):
        rows, times = m2_run.simulate(
            env.track,
            replace(car, mu=car.mu * case["grip_scale"]),
            Controller(env, path),
            env.initial[3] + case["speed_delta_mps"],
        )
    return {
        "valid": "True",
        "seconds": times[-1],
        "turn1_s": times[1],
        "turn2_s": times[2],
        "exit_kmh": rows[-1]["speed_mps"] * 3.6,
        "clearance_m": min(r["clearance_m"] for r in rows),
    }


def boundary_attempt(sim, case, path, error):
    trace, times, _, _ = sim.trace(case, sim.model(path))
    areas = bodies(trace, sim.env.p)
    i = int(np.flatnonzero(~geo.covers(sim.road, areas))[0])
    station = trace[i, 5]
    if str(error) != f"Boundary violation at {station:.2f} m":
        raise ValueError("M2 failure mismatch") from error
    clearance = geo.distance(sim.road.boundary, areas[: i + 1])
    frames = np.column_stack(
        (
            np.arange(i + 1) * 0.01,
            trace[: i + 1, 5],
            trace[: i + 1, :5],
            trace[1 : i + 2, 7],
            clearance,
        )
    )
    return {
        "failure": str(error),
        "gates": [0, *[t for t in times[1:] if 0 < t <= i * 0.01]],
        "frames": frames.round(7).tolist(),
    }


def comparison(folder, archive, weights):
    chosen = selections(folder)
    data = export(archive, weights)
    data.update(version=2, selection={"run": folder.name})
    sim = Replay()
    paths = verify(archive)
    with (folder / "scores.csv").open() as f:
        scores = {(int(r["case"]), r["policy"]): r for r in csv.DictReader(f)}
    for case in data["runs"]:
        case.update(seed=84, source="M5")
    _, test = split()
    for case in (test[0], test[104]):
        case.update(seed=21, source="Held-out")
        for label, key, model in (
            ("base", "optimized", None),
            ("early", "old25-21", paths["0-21-25000"]),
            ("late", "old250-21", paths["0-21-250000"]),
        ):
            case[label] = attempt(sim, case, model, scores[case["case"], key])
        data["runs"].append(case)
    for case in data["runs"]:
        seed = case["seed"]
        steps = chosen[str(seed)]
        path = folder / f"{seed}-{steps}.npz"
        case.update(steps=steps, hash=sha(path.read_bytes()))
        expected = (
            scores[case["case"], f"selected-{seed}"] if case["source"] == "Held-out" else None
        )
        try:
            score = original(sim, case, path)
        except ValueError as error:
            if not str(error).startswith("Boundary violation"):
                raise
            case["selected"] = boundary_attempt(sim, case, path, error)
            if expected and (
                expected["valid"] != "False"
                or abs(float(expected["failure_m"]) - case["selected"]["frames"][-1][1]) > 1e-5
            ):
                raise ValueError("Failure mismatch")
            print(case["case"], error, flush=True)
            continue
        case["selected"] = attempt(sim, case, path, score)
        if expected and (
            expected["valid"] != "True" or abs(float(expected["seconds"]) - score["seconds"]) > 1e-5
        ):
            raise ValueError("Finish mismatch")
        print(case["case"], score, flush=True)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--weights", type=Path)
    args = parser.parse_args()
    data = comparison(args.folder, args.archive, args.weights)
    dest = ROOT / "viewer/dist/m6.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, allow_nan=False, separators=(",", ":")), encoding="utf-8")
