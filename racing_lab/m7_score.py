"""Paired M7 evaluation. Each process owns its simulator and GEOS tree."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

from .m1 import write_csv
from .m1_source import ROOT, sha
from .m4_design import ALL_SEEDS, DOC
from .m4_replay import Replay
from .m6_score import selections
from .m7_design import cases
from .m7_policy import authority, calibrated, evaluate


def models(sim, folder, archive):
    lock = json.loads((folder / "selection.json").read_bytes())
    if lock["run"] != folder.name or lock["parent"] != archive.name:
        raise ValueError("Run mismatch")
    if json.loads((archive / "selection.json").read_bytes()) != json.loads(
        (DOC / "m6/selection.json").read_bytes()
    ):
        raise ValueError("M6 mismatch")
    old = selections(archive)
    paths = {s: folder / f"{s}-{lock['selected'][str(s)]}.npz" for s in ALL_SEEDS}
    for p in [
        folder / "development.csv",
        *paths.values(),
        *[ROOT / f"m7_{n}.py" for n in ("design", "policy", "train")],
    ]:
        if sha(p.read_bytes()) != lock["hashes"][p.name]:
            raise ValueError(f"Changed {p.name}")
    return [
        (s, sim.model(archive / f"{s}-{old[str(s)]}.npz"), sim.model(paths[s])) for s in ALL_SEEDS
    ]


@lru_cache(maxsize=1)
def simulator():
    return Replay()


def paired(job):
    group, case, policies = job
    sim = simulator()
    scale = case["grip_scale"]
    nominal = {**case, "grip_scale": 1.0}
    results = {"optimized": sim.score(case, sim.model(None), 0)}
    with calibrated(sim, scale):
        results["aware"] = sim.score(nominal, sim.model(None), 0)
    for seed, old, new in policies:
        results[f"m6-{seed}"] = sim.score(case, old)
        # Hold grip calibration and taper fixed while disabling M7 learning.
        with calibrated(sim, scale):
            adjusted = (old[0], old[1] * authority(scale), False)
            results[f"taper-{seed}"] = sim.score(nominal, adjusted)
        results[f"m7-{seed}"] = evaluate(sim, case, new)
    return [{"group": group, **case, "policy": name, **r} for name, r in results.items()]


def score(folder, archive, workers):
    policies = models(Replay(), folder, archive)
    _, groups = cases()
    jobs = [(group, c, policies) for group, rows in groups.items() for c in rows]
    rows = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i, group in enumerate(pool.map(paired, jobs), 1):
            rows.extend(group)
            if i % 10 == 0:
                print(i, flush=True)
    write_csv(folder / "scores.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    score(args.folder, args.archive, args.workers)
