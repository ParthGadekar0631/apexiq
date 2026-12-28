"""Fine-tune each M11 residual actor with complete on-policy episodes and PPO-Clip."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from .m1 import write_csv
from .m1_source import ROOT, sha
from .m2_track import DIGEST
from .m3_train import gae, gradient
from .m8_score import Replay, policies
from .m12_replay import rollout, warm
from .m12_track import Lesmo
from .m12_tyre import cases


def assess(sim, model, starts):
    times = []
    for case in starts:
        _, gates, _, status, _, _ = rollout(sim, case, model)
        times.append(60.0 if status else gates[-1])
    return times


def batch(sim, model, starts, rng, std):
    data = []
    for case in starts:
        noise = rng.normal(0, std, (1200, 2))
        _, _, _, _, x, rewards = rollout(sim, case, model, noise)
        pred = x @ model[1]
        done = np.zeros(len(x))
        done[-1] = 1.0
        advantage = gae(rewards, np.r_[pred[:, 2], 0.0], done)
        data.append((x, pred, noise[: len(x)], advantage))
    return [np.concatenate(items) for items in zip(*data, strict=True)]


def train(sim, folder, seed, parent):
    rng = np.random.default_rng(seed + 12000)
    basis, w = warm(parent)
    m, v = np.zeros_like(w), np.zeros_like(w)
    steps = updates = 0
    starts = iter(cases(12001, 144))
    dev = list(cases(12002, 12))
    baseline = np.array(assess(sim, (basis, w), dev))
    scores = []
    best = None
    for cycle in range(1, 25):
        std = 0.075 - 0.035 * (cycle - 1) / 23
        x, old, noise, adv = batch(sim, (basis, w), [next(starts) for _ in range(6)], rng, std)
        returns = old[:, 2] + adv
        norm = (adv - adv.mean()) / (adv.std() + 1e-8)
        steps += len(x)
        for _ in range(4):
            for idx in np.array_split(rng.permutation(len(x)), 12):
                xb = x[idx]
                g = (
                    xb.T
                    @ gradient(xb @ w, old[idx], noise[idx], norm[idx], returns[idx], std)
                    / len(idx)
                )
                updates += 1
                m = 0.9 * m + 0.1 * g
                v = 0.999 * v + 0.001 * g * g
                w -= (
                    np.array([0.000065, 0.00011, 0.00065])
                    * (m / (1 - 0.9**updates))
                    / (np.sqrt(v / (1 - 0.999**updates)) + 1e-8)
                )
        if not np.isfinite(w).all():
            raise ValueError("Invalid PPO weights")
        if cycle % 4 == 0:
            times = np.array(assess(sim, (basis, w), dev))
            failed = int((times >= 60.0).sum())
            saved = float(np.median(baseline - times) * 1000)
            path = folder / f"{seed}-{steps}.npz"
            np.savez(path, basis=basis, weights=w)
            scores.append(
                {
                    "seed": seed,
                    "cycle": cycle,
                    "steps": steps,
                    "invalid": failed,
                    "saved_ms": saved,
                    "sha256": sha(path.read_bytes()),
                }
            )
            if best is None or (failed, -saved) < best[0]:
                best = ((failed, -saved), steps)
    return scores, best[1]


def hashes():
    return {
        p.name: sha(p.read_text().encode())
        for p in [
            *(ROOT / f"m12_{name}.py" for name in ("track", "tyre", "replay", "train")),
            ROOT / "m11_physics.py",
            ROOT / "m11_replay.py",
            ROOT / "m11_score.py",
            ROOT / "m3_train.py",
            ROOT.parent / "docs/racing-lab/m11/fit.csv",
        ]
    }


@threadpool_limits.wrap(limits=1)
def main(seven, six):
    folder = ROOT / "runs" / datetime.now(UTC).strftime("M12-%Y%m%dT%H%M%S.%fZ")
    folder.mkdir()
    print(folder, flush=True)
    sim = Lesmo()
    rows = []
    selected = {}
    for seed, parent in policies(Replay(), seven, six).items():
        history, steps = train(sim, folder, seed, parent)
        rows.extend(history)
        selected[seed] = steps
        print(seed, steps, [round(row["saved_ms"], 2) for row in history], flush=True)
    write_csv(folder / "development.csv", rows)
    meta = {
        "run": folder.name,
        "parent": seven.name,
        "selected": selected,
        "geometry": DIGEST,
        "source": hashes(),
        "development": sha((folder / "development.csv").read_bytes()),
    }
    (folder / "selection.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("seven", type=Path)
    p.add_argument("six", type=Path)
    args = p.parse_args()
    main(args.seven, args.six)
