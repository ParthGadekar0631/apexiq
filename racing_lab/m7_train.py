"""Fine-tune M6 with randomized starts and clearance regularization."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from numba import njit
from threadpoolctl import threadpool_limits

from .m1 import write_csv
from .m1_source import ROOT, sha
from .m3_env import advance
from .m3_train import BATCH, DIM, gae, gradient
from .m4_design import ALL_SEEDS, DOC
from .m4_replay import Replay
from .m6_score import selections
from .m6_train import pace_curve, reward
from .m7_design import cases, domains
from .m7_policy import clearance, evaluate, inputs, penalty


@njit(cache=True)
def reset(initial, z, plant, p, domain):
    scale, speed, shift = domain
    z[:] = initial
    z[0] -= shift * np.sin(z[2])
    z[1] += shift * np.cos(z[2])
    z[3] += speed
    plant[8] = p[8] * scale


@njit(cache=True)
def rollout(table, p, initial, gates, plant, z, basis, w, noise, curve, starts, episode):
    X = np.empty((BATCH, DIM))
    preds = np.empty((BATCH + 1, 3))
    rewards = np.empty(BATCH)
    ends = np.zeros(BATCH)
    failures = 0
    stations, seconds = curve
    for i in range(BATCH + 1):
        x = inputs(table, z, basis, starts[episode, 0])
        preds[i] = x @ w
        if i == BATCH:
            break
        X[i] = x
        a, b = np.tanh(preds[i, :2] + noise[i])
        before = np.interp(z[5], stations, seconds)
        start = z[8]
        _, status = advance(table, plant, z, a, b, gates)
        delta = np.interp(z[5], stations, seconds) - before
        rewards[i] = reward(delta, z[8] - start, a, b, status) - penalty(clearance(table, p, z))
        if status:
            ends[i] = 1
            failures += int(status < 0)
            episode += 1
            reset(initial, z, plant, p, starts[episode])
    return X, preds, rewards, ends, failures, episode


def train(seed, path, folder):
    sim = Replay()
    env = sim.env
    dev, _ = cases()
    curve = pace_curve(sim)
    basis, w, _ = sim.model(path)
    rng = np.random.default_rng(73000 + seed)
    starts = domains(seed, 10000)
    plant = env.p.copy()
    z = env.initial.copy()
    reset(env.initial, z, plant, env.p, starts[0])
    episode = failures = updates = stale = 0
    m = np.zeros_like(w)
    v = np.zeros_like(w)
    rates = np.array([0.00005, 0.00005, 0.001])
    history = []
    best = None
    for offset in range(0, 60000, BATCH):
        std = 0.09 - 0.04 * offset / 60000
        noise = rng.normal(0, std, (BATCH, 2))
        X, preds, r, ends, count, episode = rollout(
            env.table,
            env.p,
            env.initial,
            env.gates,
            plant,
            z,
            basis,
            w,
            noise,
            curve,
            starts,
            episode,
        )
        failures += count
        advantages = gae(r, preds[:, 2], ends)
        returns = advantages + preds[:-1, 2]
        norm = (advantages - advantages.mean()) / (advantages.std() + 1e-8)
        for _ in range(5):
            for ix in rng.permutation(BATCH).reshape(-1, 250):
                xb = X[ix]
                g = (
                    xb.T
                    @ gradient(xb @ w, preds[ix], noise[ix], norm[ix], returns[ix], std)
                    / len(ix)
                )
                updates += 1
                m = 0.9 * m + 0.1 * g
                v = 0.999 * v + 0.001 * g * g
                w -= rates * (m / (1 - 0.9**updates)) / (np.sqrt(v / (1 - 0.999**updates)) + 1e-8)

        step = offset + BATCH
        if not np.isfinite(w).all():
            raise ValueError("Nonfinite update")
        if step % 5000:
            continue
        target = folder / f"{seed}-{step}.npz"
        np.savez(target, basis=basis, weights=w, reference=False, seed=seed, steps=step)
        model = sim.model(target)
        scores = [evaluate(sim, c, model) for c in dev]
        valid = [r for r in scores if r["valid"]]
        margins = [r["clearance_m"] for r in valid]
        rank = (len(dev) - len(valid), sum(d < 0.03 for d in margins))
        median = float(np.median([r["seconds"] for r in valid])) if valid else 30.0
        if best is None or rank < best[0] or (rank == best[0] and median < best[1] - 0.0005):
            best = rank, median, step
            stale = 0
        else:
            stale += 1
        history.append(
            {
                "seed": seed,
                "step": step,
                "episodes": episode,
                "training_failures": failures,
                "invalid": rank[0],
                "tight": rank[1],
                "min_m": min(margins, default=None),
                "median_s": median,
                "best": best[2],
                "stale": stale,
                "sha256": sha(target.read_bytes()),
            }
        )
        print(seed, step, rank, round(median, 4), best[2], flush=True)
        if stale >= 4:
            break
    return history


def worker(job):
    with threadpool_limits(limits=1):
        return train(*job)


def main(archive, workers):
    chosen = selections(archive)
    if json.loads((archive / "selection.json").read_bytes()) != json.loads(
        (DOC / "m6/selection.json").read_bytes()
    ):
        raise ValueError("Unexpected M6 archive")
    folder = ROOT / "runs" / datetime.now(UTC).strftime("M7-%Y%m%dT%H%M%S.%fZ")
    folder.mkdir()
    print(folder, flush=True)
    jobs = [(s, archive / f"{s}-{chosen[str(s)]}.npz", folder) for s in ALL_SEEDS]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        logs = list(pool.map(worker, jobs))
    write_csv(folder / "development.csv", [row for history in logs for row in history])
    selected = {h[-1]["seed"]: h[-1]["best"] for h in logs}
    files = [
        folder / "development.csv",
        *sorted(folder.glob("*.npz")),
        *[ROOT / f"m7_{n}.py" for n in ("design", "policy", "train")],
    ]
    lock = {
        "run": folder.name,
        "parent": archive.name,
        "selected": selected,
        "hashes": {p.name: sha(p.read_bytes()) for p in files},
    }
    (folder / "selection.json").write_text(json.dumps(lock, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    main(args.archive, args.workers)
