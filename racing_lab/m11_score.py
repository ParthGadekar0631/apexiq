"""Continuous paired transfer across T1–5."""

import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

import numpy as np

from .m1 import write_csv
from .m1_source import ROOT, sha
from .m2_track import DIGEST
from .m4_design import DOC
from .m8_score import Replay, policies
from .m10_design import cases
from .m10_replay import result
from .m10_track import Sector
from .m11_physics import configure
from .m11_replay import MODES, simulate


@lru_cache(maxsize=1)
def sector():
    sim = Sector()
    with (DOC / "m11/fit.csv").open() as f:
        fit = min(
            (r for r in csv.DictReader(f) if not r["failure"]), key=lambda r: float(r["loss"])
        )
    configure(sim, *[float(fit[k]) for k in ("drag", "lift", "brake")])
    # Start braking up to 4 m earlier at speed to cover actuation and observation lag.
    v = sim.table[:, 2].copy()
    sim.table[:-8, 2] = v[:-8] + np.clip((v[:-8] - 28) / 15, 0, 1) * np.minimum(0, v[8:] - v[:-8])
    return sim


def fresh():
    rng = np.random.default_rng(110003)
    for i, template in enumerate(cases()[:30]):
        kind = i % 6
        high, low = rng.uniform(1, 1.06), rng.uniform(0.90, 0.93)
        start = low if kind == 4 else high
        if kind == 0:
            start = rng.uniform(0.9, 1.06)
        target = start if kind == 0 else (high if kind == 4 else low)
        onset = rng.uniform(
            *[(1400, 1500), (1280, 1520), (1920, 2050), (2090, 2140), (1880, 1990), (755, 825)][
                kind
            ]
        )
        yield {
            **template,
            "case": 101 + i,
            "onset": round(onset, 5),
            "start": round(start, 5),
            "target": round(target, 5),
            "noise_seed": int(rng.integers(2**31)),
            "speed_delta_mps": round(rng.uniform(-3, 3), 5),
            "lateral_m": round(rng.uniform(-1.4, 1.4), 5),
        }


def paired(job):
    case, group = job
    sim = sector()
    return [
        {**case, "mode": mode, "seed": seed, **result(simulate(sim, case, model, mode), case)}
        for mode in (MODES if case["case"] <= 60 else ("noisy", "stress"))
        for seed, model in (group.items() if mode != "aware" else [(0, next(iter(group.values())))])
    ]


def lock(seven):
    files = [ROOT / f"m10_{name}.py" for name in ("design", "track", "replay", "score")]
    files.extend(ROOT / f"m8_{name}.py" for name in ("estimate", "design"))
    files.extend(ROOT / f"m11_{n}.py" for n in ("score", "replay", "physics", "fit"))
    files.extend([DOC / "m11/fit.csv", DOC / "m11/bands.csv"])
    return {
        "parent": seven.name,
        "geometry": DIGEST,
        "cases": cases(),
        "fresh": list(fresh()),
        "source": {p.name: sha(p.read_text().encode()) for p in files},
    }


def score(seven, six, workers):
    group = policies(Replay(), seven, six)
    folder = ROOT / "runs" / datetime.now(UTC).strftime("M11-%Y%m%dT%H%M%S.%fZ")
    folder.mkdir()
    print(folder, flush=True)
    meta = lock(seven)
    (folder / "lock.json").write_text(json.dumps({"run": folder.name, **meta}, indent=2) + "\n")
    rows = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i, batch in enumerate(pool.map(paired, [(c, group) for c in meta["cases"]]), 1):
            rows.extend(batch)
            if i % 10 == 0:
                print(i, flush=True)
        write_csv(folder / "scores.csv", rows)
        runs = pool.map(paired, [(c, group) for c in meta["fresh"]])
        write_csv(folder / "fresh.csv", [r for batch in runs for r in batch])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seven", type=Path)
    parser.add_argument("six", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    score(args.seven, args.six, args.workers)
