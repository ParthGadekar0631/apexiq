"""CPU PPO-Clip with Gaussian actions, fixed nonlinear features and separate value head."""

import argparse
import json
import subprocess
import time
from datetime import UTC, datetime

import numpy as np
import psutil
from numba import njit
from threadpoolctl import threadpool_limits

from .m1_source import ROOT, sha
from .m3_env import OBS, Chicane, advance, observe

BATCH = 1250
HIDDEN = 32
DIM = OBS + HIDDEN + 1
SEEDS = (21, 42, 63)


@njit(cache=True)
def features(o, basis):
    x = np.empty(DIM)
    x[:OBS] = o
    for j in range(HIDDEN):
        value = basis[j, OBS]
        for k in range(OBS):
            value += basis[j, k] * o[k]
        x[OBS + j] = np.tanh(value)
    x[-1] = 1.0
    return x


@njit(cache=True)
def collect(table, p, initial, gates, ref, z, basis, weights, noise):
    n = len(noise)
    X = np.empty((n, DIM))
    preds = np.empty((n + 1, 3))
    rewards = np.empty(n)
    ends = np.zeros(n)
    count = np.zeros(3)
    for i in range(n + 1):
        x = features(observe(table, z, ref), basis)
        for j in range(3):
            preds[i, j] = 0.0
            for k in range(DIM):
                preds[i, j] += x[k] * weights[k, j]
        if i == n:
            break
        X[i] = x
        a = np.tanh(preds[i, 0] + noise[i, 0])
        b = np.tanh(preds[i, 1] + noise[i, 1])
        rewards[i], status = advance(table, p, z, a, b, gates)
        if status:
            ends[i] = 1.0
            count[0 if status == 1 else -status] += 1
            z[:] = initial
    return X, preds, rewards, ends, count


@njit(cache=True)
def gae(rewards, values, ends):
    adv = np.zeros_like(rewards)
    last = 0.0
    for i in range(len(rewards) - 1, -1, -1):
        last = rewards[i] - values[i] + 0.995 * (1 - ends[i]) * (values[i + 1] + 0.95 * last)
        adv[i] = last
    return adv


def gradient(pred, old, noise, adv, returns, std):
    # The tanh Jacobian cancels in the ratio for the same sampled latent action.
    error = old[:, :2] + noise - pred[:, :2]
    logratio = (noise**2 - error**2).sum(axis=1) / (2 * std**2)
    ratio = np.exp(np.clip(logratio, -30, 30))
    stop = ((adv > 0) & (ratio > 1.2)) | ((adv < 0) & (ratio < 0.8))
    g = np.zeros_like(pred)
    g[:, :2] = np.where(stop, 0.0, -adv * ratio)[:, None] * error / std**2
    g[:, 2] = pred[:, 2] - returns
    return g


def train(env, folder, seed, steps):
    rng = np.random.default_rng(seed)
    basis = rng.normal(0, 0.55, (HIDDEN, OBS + 1))
    w = np.zeros((DIM, 3))
    m = np.zeros_like(w)
    v = np.zeros_like(w)
    z = env.initial.copy()
    updates = 0
    process = psutil.Process()
    start = time.perf_counter()
    rss = 0
    logs = []
    folder.mkdir()
    for offset in range(0, steps, BATCH):
        std = 0.24 - 0.13 * offset / steps
        noise = rng.normal(0, std, (BATCH, 2))
        X, preds, r, ends, counts = collect(
            env.table, env.p, env.initial, env.gates, env.reference, z, basis, w, noise
        )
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
                w -= (
                    np.array([0.00035, 0.00035, 0.003])
                    * (m / (1 - 0.9**updates))
                    / (np.sqrt(v / (1 - 0.999**updates)) + 1e-8)
                )
        if not np.isfinite(w).all():
            raise ValueError("Nonfinite PPO update")
        end = offset + BATCH
        rss = max(rss, process.memory_info().rss)
        logs.append(
            {
                "step": end,
                "finish": int(counts[0]),
                "invalid": int(counts[1]),
                "timeout": int(counts[2]),
                "reward": float(r.sum()),
                "std": std,
            }
        )
        if end % 25000 == 0 or end == steps:
            np.savez(
                folder / f"{end}.npz",
                basis=basis,
                weights=w,
                reference=env.reference,
                seed=seed,
                steps=end,
            )
            (folder / "updates.json").write_text(json.dumps(logs, indent=2))
    elapsed = time.perf_counter() - start
    result = dict(
        seed=seed,
        reference=env.reference,
        steps=steps,
        seconds=elapsed,
        steps_s=steps / elapsed,
        rss_mib=rss / 2**20,
        **{k: sum(r[k] for r in logs) for k in ("finish", "invalid", "timeout")},
    )
    print(result, flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    folder = ROOT / "runs" / datetime.now(UTC).strftime("M3-%Y%m%dT%H%M%S.%fZ")
    folder.mkdir(parents=True)
    print(folder, flush=True)
    env = Chicane()
    steps = 250000 if args.full else 10000
    meta = {
        "revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "hashes": {
            p.name: sha(p.read_bytes())
            for p in [
                *sorted(ROOT.glob("m3*.py")),
                ROOT / "requirements.txt",
                ROOT.parent / "docs/racing-lab/m2/profiles.csv",
            ]
        },
        "runs": [],
    }
    with threadpool_limits(limits=1):
        for ref in (False, True) if args.full else (False,):
            env.reference = ref
            for seed in SEEDS if args.full else (21,):
                meta["runs"].append(train(env, folder / f"{int(ref)}-{seed}", seed, steps))
                (folder / "training.json").write_text(json.dumps(meta, indent=2))
    print("Complete", folder.name, flush=True)


if __name__ == "__main__":
    main()
