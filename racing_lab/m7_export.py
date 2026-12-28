"""Check selected replays against original M2 and build a local M7 comparison."""

import argparse
import csv
import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import numpy as np

from . import m2_run
from .m1_source import ROOT
from .m2_physics import State, Vehicle
from .m3_env import command
from .m4_replay import Replay
from .m5_export import attempt, export
from .m6_export import boundary_attempt
from .m6_score import selections
from .m7_design import cases
from .m7_policy import calibrated, inputs
from .m7_score import models


def original(sim, case, model, score):
    env = sim.env
    basis, w, _ = model
    scale = case["grip_scale"]
    z = env.initial.copy()

    def shifted(x, y, yaw, v):
        d = case["lateral_m"]
        return State(x - d * np.sin(yaw), y + d * np.cos(yaw), yaw, v)

    def controller(state, s):
        z[:6] = state.x, state.y, state.yaw, state.speed, state.steer, s
        latent = inputs(env.table, z, basis, scale) @ w[:, :2]
        z[6:8] = command(env.table, env.p, z, *np.tanh(latent))
        return z[6], z[7]

    car = Vehicle()
    with patch.object(m2_run, "State", shifted), calibrated(sim, scale):
        rows, times = m2_run.simulate(
            env.track,
            replace(car, mu=car.mu * scale),
            controller,
            env.initial[3] + case["speed_delta_mps"],
        )
    if score["valid"] != "True":
        raise ValueError("Unexpected M2 finish")
    keys = ("turn1_s", "turn2_s", "seconds", "clearance_m", "exit_kmh")
    actual = [*times[1:], min(r["clearance_m"] for r in rows), rows[-1]["speed_mps"] * 3.6]
    np.testing.assert_allclose(actual, [float(score[k]) for k in keys], atol=6e-6, rtol=0)
    fields = (
        "t_s",
        "s_m",
        "x_m",
        "y_m",
        "yaw_rad",
        "speed_mps",
        "steer_rad",
        "pedal",
        "clearance_m",
    )
    return {"frames": [[round(r[k], 7) for k in fields] for r in rows], "gates": times}


def comparison(folder, archive, m4):
    data = export(m4, None)
    data.update(version=3, run=folder.name, runs=[])
    sim = Replay()
    policies = {seed: new for seed, _, new in models(sim, folder, archive)}
    old = selections(archive)
    with (folder / "scores.csv").open() as f:
        scores = {(r["group"], int(r["case"]), r["policy"]): r for r in csv.DictReader(f)}
    groups = cases()[1]
    for group, index, seed in [
        ("regression", 0, 21),
        ("regression", 1, 84),
        ("uniform", 0, 21),
        ("low", 0, 42),
    ]:
        case = groups[group][index]
        key = (group, case["case"])
        base = attempt(sim, case, None, scores[*key, "optimized"])
        prev = archive / f"{seed}-{old[str(seed)]}.npz"
        score = scores[*key, f"m6-{seed}"]
        if score["valid"] == "True":
            early = attempt(sim, case, prev, score)
        else:
            reason = ValueError(f"Boundary violation at {float(score['failure_m']):.2f} m")
            early = boundary_attempt(sim, case, prev, reason)
        late = original(sim, case, policies[seed], scores[*key, f"m7-{seed}"])
        data["runs"].append(
            {
                **case,
                "source": group.title(),
                "seed": seed,
                "base": base,
                "early": early,
                "late": late,
            }
        )
        print(key, seed, early.get("failure", early["gates"][-1]), late["gates"][-1], flush=True)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "archive", "m4"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    data = comparison(args.folder, args.archive, args.m4)
    dest = ROOT / "viewer/dist/m7.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, allow_nan=False, separators=(",", ":")), encoding="utf8")
