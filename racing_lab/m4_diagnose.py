"""Nominal-case interventions. Never tune on the paired stress scenarios."""

import argparse
from pathlib import Path

import numpy as np
from numba import njit
from threadpoolctl import threadpool_limits

from .m1 import write_csv
from .m3_env import advance, observe
from .m3_train import BATCH, DIM, HIDDEN, OBS, features, gae, gradient
from .m4_design import ALL_SEEDS, STEPS, verify
from .m4_replay import Replay

NOMINAL = {"grip_scale": 1.0, "lateral_m": 0.0, "speed_delta_mps": 0.0}


@njit(cache=True)
def rollout(table, p, initial, gates, ref, z, basis, weights, noise, remove_penalty):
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
        steer, pedal = z[6], z[7]
        rewards[i], status = advance(table, p, z, a, b, gates)
        if remove_penalty:
            rewards[i] += 0.003 * (100 * (z[6] - steer) ** 2 + (z[7] - pedal) ** 2)
        if status:
            ends[i] = 1.0
            failures += int(status < 0)
            z[:] = initial
    return X, preds, rewards, ends, failures


def refit(env, ref, seed, variant):
    # Reproduce M3, holding initial weights, noise draws and batch ordering fixed.
    rng = np.random.default_rng(seed)
    basis = rng.normal(0, 0.55, (HIDDEN, OBS + 1))
    w = np.zeros((DIM, 3))
    m = np.zeros_like(w)
    v = np.zeros_like(w)
    z = env.initial.copy()
    rate = 0.000035 if variant == "slow_actor" else 0.00035
    rates = np.array([rate, rate, 0.003])
    failures = updates = 0
    for offset in range(0, 250000, BATCH):
        std = 0.24 if variant == "fixed_noise" else 0.24 - 0.13 * offset / 250000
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
            variant == "no_smoothness",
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
    return (basis, w, ref), failures


def diagnose(folder):
    paths = verify(folder)
    sim = Replay()
    controls = []
    trials = []
    for ref in (False, True):
        for seed in ALL_SEEDS:
            for steps in STEPS:
                model = sim.model(paths[f"{int(ref)}-{seed}-{steps}"])
                for mode in (1, 2, 3):
                    score = sim.score(NOMINAL, model, mode)
                    trace, *_ = sim.trace(NOMINAL, model, mode)
                    u = trace[1::5, 6:8]
                    changes = np.diff(np.vstack([np.zeros(2), u]), axis=0)
                    penalty = 0.003 * np.sum(changes**2 * [100, 1])
                    controls.append(
                        dict(
                            reference=ref,
                            seed=seed,
                            steps=steps,
                            mode=mode,
                            penalty=penalty,
                            actor_norm=np.linalg.norm(model[1][:, :2]),
                            **score,
                        )
                    )
    write_csv(folder / "controls.csv", controls)
    with threadpool_limits(limits=1):
        for ref in (False, True):
            for seed in ALL_SEEDS:
                expected = sim.model(paths[f"{int(ref)}-{seed}-250000"])
                for variant in ("original", "slow_actor", "fixed_noise", "no_smoothness"):
                    model, failures = refit(sim.env, ref, seed, variant)
                    if variant == "original":
                        for value, target in zip(model[:2], expected[:2], strict=True):
                            np.testing.assert_array_equal(value, target)
                    score = sim.score(NOMINAL, model)
                    trials.append(
                        dict(
                            reference=ref,
                            seed=seed,
                            variant=variant,
                            training_failures=failures,
                            actor_norm=np.linalg.norm(model[1][:, :2]),
                            **score,
                        )
                    )
                print("Verified", ref, seed, flush=True)
    write_csv(folder / "refits.csv", trials)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    diagnose(parser.parse_args().folder)
