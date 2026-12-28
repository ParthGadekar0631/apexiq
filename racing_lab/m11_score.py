"""Continuous paired transfer across T1–5."""

import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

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
    return sim


def paired(job):
    case, group = job
    sim = sector()
    return [
        {**case, "mode": mode, "seed": seed, **result(simulate(sim, case, model, mode), case)}
        for mode in MODES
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seven", type=Path)
    parser.add_argument("six", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    score(args.seven, args.six, args.workers)
