"""Verify private selections before paired swept-body evaluation."""

import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

from .m1 import write_csv
from .m1_source import sha
from .m2_track import DIGEST
from .m8_score import Replay, policies
from .m12_replay import simulate, warm
from .m12_track import Lesmo
from .m12_train import hashes
from .m12_tyre import cases


def models(folder, seven, six):
    lock = json.loads((folder / "selection.json").read_bytes())
    dev = folder / "development.csv"
    if (
        lock["run"] != folder.name
        or lock["geometry"] != DIGEST
        or lock["source"] != hashes()
        or lock["parent"] != seven.name
        or sha(dev.read_bytes()) != lock["development"]
    ):
        raise ValueError("Changed experiment")
    with dev.open() as f:
        history = list(csv.DictReader(f))
    result = {}
    for seed, parent in policies(Replay(), seven, six).items():
        best = min(
            (r for r in history if int(r["seed"]) == seed),
            key=lambda r: (int(r["invalid"]), -float(r["saved_ms"])),
        )
        steps = int(best["steps"])
        path = folder / f"{seed}-{steps}.npz"
        if lock["selected"][str(seed)] != steps or sha(path.read_bytes()) != best["sha256"]:
            raise ValueError("Wrong checkpoint")
        old = warm(parent)
        with np.load(path, allow_pickle=False) as data:
            new = data["basis"], data["weights"]
        if not np.array_equal(old[0], new[0]) or np.array_equal(old[1][:, :2], new[1][:, :2]):
            raise ValueError("Missing actor update")
        result[seed] = {"M11": old, "M12": new}
    return result


def result(run):
    trace, times, log, dist, reason = run
    return {
        "reason": reason,
        "failure_m": trace[-2, 5] if reason else None,
        "clearance_m": float(dist.min()),
        "join_s": None if reason else times[7],
        "t6_s": None if reason else times[8],
        "t7_s": None if reason else times[9],
        "seconds": None if reason else times[-1],
        "peak_c": log[:, 6].max(),
        "end_c": log[-1, 6],
        "wear_pp": 100 * (log[-1, 7] - log[0, 7]),
        "exit_kmh": None
        if reason
        else np.interp(times[-1] * 100, np.arange(len(trace)), trace[:, 3]) * 3.6,
    }


@lru_cache(maxsize=1)
def sector():
    return Lesmo()


def paired(job):
    c, group = job
    return [
        {**c, "seed": s, "policy": name, **result(simulate(sector(), c, m))}
        for s, pair in group.items()
        for name, m in pair.items()
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("folder", "seven", "six"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    group = models(args.folder, args.seven, args.six)
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for i, batch in enumerate(pool.map(paired, [(c, group) for c in cases(12003, 60)]), 1):
            rows.extend(batch)
            if i % 10 == 0:
                print(i, flush=True)
    write_csv(args.folder / "scores.csv", rows)
