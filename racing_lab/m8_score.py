"""Evaluate frozen policies on paired, time-varying M2 simulations."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from .m1 import write_csv
from .m1_source import ROOT, sha
from .m4_design import DOC
from .m7_score import Replay, models
from .m8_design import MODES, cases
from .m8_replay import result, simulate


def policies(sim, seven, six):
    if json.loads((seven / "selection.json").read_bytes()) != json.loads(
        (DOC / "m7/selection.json").read_bytes()
    ):
        raise ValueError("Unexpected M7 selection")
    return {s: new for s, _, new in models(sim, seven, six)}


@lru_cache(maxsize=1)
def simulator():
    return Replay()


def paired(job):
    case, group = job
    sim = simulator()
    return [
        {**case, "seed": seed, "mode": mode, **result(simulate(sim, case, model, mode))}
        for seed, model in group.items()
        for mode in MODES
    ]


def fingerprints():
    files = [ROOT / f"m8_{name}.py" for name in ("design", "estimate", "replay", "score")]
    return {f.name: sha(f.read_text().encode()) for f in files}


def score(seven, six, workers):
    group = policies(Replay(), seven, six)
    folder = ROOT / "runs" / datetime.now(UTC).strftime("M8-%Y%m%dT%H%M%S.%fZ")
    folder.mkdir()
    print(folder, flush=True)
    meta = {"run": folder.name, "parent": seven.name, "source": fingerprints(), "cases": cases()}
    (folder / "lock.json").write_text(json.dumps(meta, indent=2) + "\n")
    rows = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i, batch in enumerate(pool.map(paired, [(c, group) for c in meta["cases"]]), 1):
            rows.extend(batch)
            if i % 10 == 0:
                print(i, flush=True)
    write_csv(folder / "scores.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seven", type=Path)
    parser.add_argument("six", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    score(args.seven, args.six, args.workers)
