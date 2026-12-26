"""Score deterministic actions using unchanged M2 geometry, dynamics and swept-body checks."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from .m1 import write_csv
from .m1_source import ROOT, sha
from .m2_physics import Vehicle
from .m2_run import simulate
from .m3_env import Chicane, command, observe
from .m3_line import diagnostic
from .m3_train import DIM, HIDDEN, OBS, SEEDS, features
from .policy import WEIGHTS_SHA, FrozenDQN, checked_bytes
from .synthetic import RaceCar


class Controller:
    def __init__(self, env, checkpoint=None, dqn=None):
        self.env = env
        self.z = env.initial.copy()
        self.dqn = dqn
        self.model = None
        if checkpoint:
            with np.load(checkpoint, allow_pickle=False) as model:
                self.model = model["basis"], model["weights"]
                self.reference = bool(model["reference"])
                for array, shape in zip(self.model, [(HIDDEN, OBS + 1), (DIM, 3)], strict=True):
                    if array.shape != shape or not np.isfinite(array).all():
                        raise ValueError("Malformed checkpoint")

    def __call__(self, state, s):
        self.z[:6] = state.x, state.y, state.yaw, state.speed, state.steer, s
        a = b = 0.0
        if self.model:
            basis, w = self.model
            o = observe(self.env.table, self.z, self.reference)
            a, b = np.tanh(features(o, basis) @ w[:, :2])
        steer, pedal = command(self.env.table, self.env.p, self.z, a, b)
        if self.dqn:
            action = diagnostic(self.dqn, self.env.track, state, s)
            steer = (action - 1) * np.arctan(Vehicle().wheelbase * RaceCar.steering / RaceCar.speed)
        self.z[6:8] = steer, pedal
        return steer, pedal


def trial(env, policy, dt=0.01):
    try:
        rows, times = simulate(env.track, Vehicle(), policy, env.initial[3], dt)
    except ValueError as exc:
        return {"valid": False, "reason": str(exc)}, []
    return {
        "valid": True,
        "seconds": times[-1],
        "turn1_s": times[1],
        "turn2_s": times[2],
        "clearance_m": min(r["clearance_m"] for r in rows),
        "exit_kmh": rows[-1]["speed_mps"] * 3.6,
    }, rows


def evaluate(folder, weights):
    meta = json.loads((folder / "training.json").read_bytes())
    if len(meta["runs"]) != 6:
        raise ValueError("Incomplete experiment")
    env = Chicane()
    center = Chicane(track=env.track, optimized=False)
    out = ROOT / "runs" / datetime.now(UTC).strftime("M3-score-%Y%m%dT%H%M%S.%fZ")
    out.mkdir()
    print(out, flush=True)
    results = []

    def record(name, model, checkpoint=None, dqn=None, dt=0.01, **info):
        score, rows = trial(model, Controller(model, checkpoint, dqn), dt)
        result = {"policy": name, "dt": dt, **info, **score}
        if checkpoint:
            result["sha256"] = sha(checkpoint.read_bytes())
        results.append(result)
        if rows and dt == 0.01 and info.get("steps", 250000) == 250000:
            write_csv(out / f"{name}-{info.get('seed', 0)}.csv", rows)
        if not score["valid"] or info.get("steps", 250000) == 250000:
            print(result, flush=True)

    record("center", center)
    record("optimized", env)
    if weights:
        record("dqn", center, dqn=FrozenDQN(checked_bytes(weights, WEIGHTS_SHA)))
    for ref in (0, 1):
        for seed in SEEDS:
            for steps in range(25000, 250001, 25000):
                path = folder / f"{ref}-{seed}" / f"{steps}.npz"
                with np.load(path, allow_pickle=False) as m:
                    if (int(m["seed"]), int(m["steps"]), int(m["reference"])) != (seed, steps, ref):
                        raise ValueError("Mismatched checkpoint")
                record("ppo_ref" if ref else "ppo", env, path, seed=seed, steps=steps)
                if steps == 250000:
                    record("ppo_ref" if ref else "ppo", env, path, dt=0.005, seed=seed, steps=steps)
    record("optimized", env, dt=0.005)
    write_csv(out / "scores.csv", results)
    print("Complete", out, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--weights", type=Path)
    args = parser.parse_args()
    evaluate(args.folder, args.weights)
