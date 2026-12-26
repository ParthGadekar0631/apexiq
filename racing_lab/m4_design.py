"""Freeze paired M4 cases and checkpoint identities before the first evaluation."""

import argparse
import csv
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from .m1 import write_csv
from .m1_source import ROOT, sha
from .m3_env import Chicane
from .m3_train import SEEDS, train

ALL_SEEDS = (*SEEDS, 84, 105)
STEPS = (25000, 250000)
N = 120
DOC = ROOT.parent / "docs/racing-lab"
RNG = 41027


def scenarios():
    rng = np.random.default_rng(RNG)
    return [
        {
            "case": i + 1,
            "grip_scale": round(float(g), 5),
            "speed_delta_mps": round(float(v), 5),
            "lateral_m": round(float(y), 5),
        }
        for i, (g, v, y) in enumerate(rng.uniform([0.90, -3, -1.4], [1.06, 3, 1.4], (N, 3)))
    ]


def files(base, extra):
    with (DOC / "m3/scores.csv").open() as f:
        expected = {
            (r["policy"] == "ppo_ref", int(r["seed"]), int(r["steps"])): r["sha256"]
            for r in csv.DictReader(f)
            if r["seed"] and r["dt"] == "0.01"
        }
    paths = {}
    for ref in (0, 1):
        for seed in ALL_SEEDS:
            for steps in range(25000, 250001, 25000):
                path = (base if seed in SEEDS else extra) / f"{ref}-{seed}" / f"{steps}.npz"
                if seed in SEEDS and sha(path.read_bytes()) != expected[ref, seed, steps]:
                    raise ValueError(f"Changed M3 checkpoint {path}")
                with np.load(path, allow_pickle=False) as m:
                    if (int(m["reference"]), int(m["seed"]), int(m["steps"])) != (ref, seed, steps):
                        raise ValueError("Checkpoint identity mismatch")
                paths[f"{ref}-{seed}-{steps}"] = path
    return paths


def lock(base, folder):
    paths = files(base, folder)
    return {
        "run": folder.name,
        "base": base.name,
        "case_seed": RNG,
        "cases": scenarios(),
        "checkpoints": {k: sha(p.read_bytes()) for k, p in paths.items()},
        "code": {
            p.name: sha(p.read_bytes())
            for p in [
                *sorted(ROOT.glob("m[23]*.py")),
                ROOT / "requirements.txt",
                DOC / "m2/profiles.csv",
            ]
        },
    }


def prepare(base):
    folder = ROOT / "runs" / datetime.now(UTC).strftime("M4-%Y%m%dT%H%M%S.%fZ")
    folder.mkdir()
    print(folder, flush=True)
    env = Chicane()
    extra = []
    with threadpool_limits(limits=1):
        for ref in (0, 1):
            env.reference = bool(ref)
            for seed in ALL_SEEDS[len(SEEDS) :]:
                extra.append(train(env, folder / f"{ref}-{seed}", seed, 250000))
    write_csv(folder / "extra.csv", extra)
    (folder / "lock.json").write_text(json.dumps(lock(base, folder), indent=2) + "\n")
    return folder


def verify(folder):
    frozen = json.loads((folder / "lock.json").read_bytes())
    base = ROOT / "runs" / frozen["base"]
    if frozen != lock(base, folder):
        raise ValueError("Inputs no longer match the evaluation lock")
    return files(base, folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    prepare(parser.parse_args().base)
