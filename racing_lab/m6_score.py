"""Verify frozen selections and score against archived no-reference models."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

from .m1 import write_csv
from .m1_source import ROOT, sha
from .m4_design import ALL_SEEDS, DOC, verify
from .m4_replay import Replay
from .m4_summary import bootstrap
from .m6_design import split


def selections(folder):
    lock = json.loads((folder / "selection.json").read_bytes())
    if folder.name != lock["run"] or set(lock["selected"]) != {str(s) for s in ALL_SEEDS}:
        raise ValueError("Unknown M6 run")
    for path in [
        ROOT / "m6_train.py",
        ROOT / "m6_design.py",
        folder / "development.csv",
        *[folder / f"{s}-{k}.npz" for s in ALL_SEEDS for k in (25000, lock["selected"][str(s)])],
    ]:
        if sha(path.read_bytes()) != lock["hashes"][path.name]:
            raise ValueError(f"Changed input {path.name}")
    return lock["selected"]


def summary(times):
    rows = []
    for a, b in [
        ("selected", "optimized"),
        ("selected", "old25"),
        ("selected", "old250"),
        ("selected", "new25"),
        ("new25", "old25"),
        ("old25", "optimized"),
        ("old250", "optimized"),
    ]:
        delta = (times[a] - times[b]) * 1000
        valid = np.isfinite(delta)
        complete = valid.all()
        lo, hi = bootstrap(delta) if complete else (None, None)
        rows.append(
            {
                "candidate": a,
                "reference": b,
                "pairs": int(valid.sum()),
                "wins": int((delta < 0).sum()),
                "median_ms": np.median(np.median(delta, axis=1)) if complete else None,
                "lower_ms": lo,
                "upper_ms": hi,
            }
        )
    return rows


@lru_cache(maxsize=1)
def simulator():
    # Each worker owns its GEOS tree. No shared geometry across threads.
    return Replay()


def paired(job):
    case, models = job
    sim = simulator()
    return [
        {**case, "policy": key, **sim.score(case, model, 0 if key == "optimized" else 3)}
        for key, model in models.items()
    ]


def score(folder, archive, workers):
    chosen = selections(folder)
    if json.loads((archive / "lock.json").read_bytes()) != json.loads(
        (DOC / "m4/lock.json").read_bytes()
    ):
        raise ValueError("Unexpected M4 archive")
    paths = verify(archive)
    sim = Replay()
    models = {"optimized": sim.model(None)}
    for seed in ALL_SEEDS:
        for label, path in (
            ("old25", paths[f"0-{seed}-25000"]),
            ("old250", paths[f"0-{seed}-250000"]),
            ("new25", folder / f"{seed}-25000.npz"),
            ("selected", folder / f"{seed}-{chosen[str(seed)]}.npz"),
        ):
            models[f"{label}-{seed}"] = sim.model(path)
    _, cases = split()
    rows = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i, group in enumerate(pool.map(paired, ((c, models) for c in cases)), 1):
            rows.extend(group)
            if i % 10 == 0:
                print(i, flush=True)
    write_csv(folder / "scores.csv", rows)
    times = {
        key: np.array([r.get("seconds", np.nan) for r in rows if r["policy"] == key])
        for key in models
    }
    matrix = {
        label: np.stack([times[f"{label}-{s}"] for s in ALL_SEEDS])
        for label in ("old25", "old250", "new25", "selected")
    }
    write_csv(folder / "summary.csv", summary({**matrix, "optimized": times["optimized"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    score(args.folder, args.archive, args.workers)
