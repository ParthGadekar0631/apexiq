"""Nominal PPO with a pace-relative reward and independent development replays."""

import json
from datetime import UTC, datetime
from math import inf

import numpy as np
from numba import njit
from threadpoolctl import threadpool_limits

from .m1 import write_csv
from .m1_source import ROOT, sha
from .m3_env import advance, observe
from .m3_train import BATCH, DIM, HIDDEN, OBS, features, gae, gradient
from .m4_design import ALL_SEEDS
from .m4_diagnose import NOMINAL
from .m4_replay import Replay
from .m6_design import Stopper, split


@njit(cache=True)
def reward(seconds, elapsed, a, b, status):
    return 100 * (seconds - elapsed) - 0.01 * a * a - 0.04 * b * b - (1000 if status < 0 else 0)


def pace_curve(sim):
    rows, times, _, status = sim.trace(NOMINAL, sim.model(None), 0)
    if status or not (np.diff(rows[:, 5]) > 0).all():
        raise ValueError("Invalid pace reference")
    stations = rows[:, 5].copy()
    seconds = np.arange(len(rows)) * 0.01
    stations[-1], seconds[-1] = sim.env.gates[-1], times[-1]
    return stations, seconds


# M4 matched refit loop adapted here to preserve the locked M3/M4 implementation.
@njit(cache=True)
def rollout(table, p, initial, gates, ref, z, basis, weights, noise, curve):
    X = np.empty((BATCH, DIM))
    preds = np.empty((BATCH + 1, 3))
    rewards = np.empty(BATCH)
    ends = np.zeros(BATCH)
    failures = 0
    for i in range(BATCH + 1):
        x = features(observe(table, z, ref), basis)
        for j in range(3):
            preds[i, j] = 0.0
            for k in range(DIM):
                preds[i, j] += x[k] * weights[k, j]
        if i == BATCH:
            break
        X[i] = x
        a = np.tanh(preds[i, 0] + noise[i, 0])
        b = np.tanh(preds[i, 1] + noise[i, 1])
        stations, seconds = curve
        before = np.interp(z[5], stations, seconds)
        start = z[8]
        _, status = advance(table, p, z, a, b, gates)
        delta = np.interp(z[5], stations, seconds) - before
        rewards[i] = reward(delta, z[8] - start, a, b, status)
        if status:
            ends[i] = 1.0
            failures += int(status < 0)
            z[:] = initial
    return X, preds, rewards, ends, failures


def train(sim, seed, folder, dev, baseline, curve, history):
    env = sim.env
    ref = False
    stopper = Stopper()
    rng = np.random.default_rng(seed)
    basis = rng.normal(0, 0.55, (HIDDEN, OBS + 1))
    w = np.zeros((DIM, 3))
    m = np.zeros_like(w)
    v = np.zeros_like(w)
    z = env.initial.copy()
    rate = 0.00035
    rates = np.array([rate, rate, 0.003])
    failures = updates = 0
    for offset in range(0, 250000, BATCH):
        std = 0.24 - 0.13 * offset / 250000
        noise = rng.normal(0, std, (BATCH, 2))
        X, preds, r, ends, count = rollout(
            env.table,
            env.p,
            env.initial,
            env.gates,
            ref,
            z,
            basis,
            w,
            noise,
            curve,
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
            raise ValueError("Nonfinite PPO update")
        if step % 5000:
            continue
        path = folder / f"{seed}-{step}.npz"
        np.savez(path, basis=basis, weights=w, reference=False, seed=seed, steps=step)
        model = sim.model(path)
        scores = [sim.score(c, model) for c in dev]
        losses = [r["seconds"] - t for r, t in zip(scores, baseline, strict=True) if r["valid"]]
        invalid = len(dev) - len(losses)
        loss = float(np.median(losses)) if losses else inf
        stop = stopper.update(step, invalid, loss)
        history.append(
            {
                "seed": seed,
                "step": step,
                "training_failures": failures,
                "invalid": invalid,
                "median_ms": 1000 * loss if losses else None,
                "best": stopper.best,
                "stale": stopper.stale,
                "sha256": sha(path.read_bytes()),
            }
        )
        if stop:
            if stopper.invalid:
                raise ValueError("No fully valid checkpoint")
            print(seed, step, stopper.best, round(1000 * stopper.loss, 3), flush=True)
            return stopper.best
    raise RuntimeError("Missing stopping decision")


def main():
    folder = ROOT / "runs" / datetime.now(UTC).strftime("M6-%Y%m%dT%H%M%S.%fZ")
    folder.mkdir()
    print(folder, flush=True)
    dev, _ = split()
    sim = Replay()
    baseline = [sim.score(c, sim.model(None), 0)["seconds"] for c in dev]
    curve = pace_curve(sim)
    history = []
    with threadpool_limits(limits=1):
        chosen = {
            seed: train(sim, seed, folder, dev, baseline, curve, history) for seed in ALL_SEEDS
        }
    write_csv(folder / "development.csv", history)
    lock = {
        "run": folder.name,
        "selected": chosen,
        "hashes": {
            p.name: sha(p.read_bytes())
            for p in [
                *sorted(folder.glob("*.npz")),
                folder / "development.csv",
                ROOT / "m6_design.py",
                ROOT / "m6_train.py",
            ]
        },
    }
    (folder / "selection.json").write_text(json.dumps(lock, indent=2) + "\n")


if __name__ == "__main__":
    main()
