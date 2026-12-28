"""Grip is known and constant within a simulated episode."""

from contextlib import contextmanager
from math import cos, sin, sqrt

from numba import njit

from .m2_track import MARGIN
from .m3_env import observe
from .m3_train import features


@njit(cache=True)
def grip_feature(scale):
    return (scale - 1.0) * 5.0


@njit(cache=True)
def authority(scale):
    return min(1.0, max(0.25, 0.25 + 16 * (scale - 0.90)))


@njit(cache=True)
def inputs(table, z, basis, scale):
    obs = observe(table, z, False)
    # Reuse the inactive speed-reference slot in the M6 network.
    obs[10] = grip_feature(scale)
    x = features(obs, basis)
    x[:-1] *= authority(scale)
    x[-1] = authority(scale)
    return x


@njit(cache=True)
def clearance(table, p, z):
    # Distance of nearby sampled edge points to the oriented vehicle rectangle.
    c, h = cos(z[2]), sin(z[2])
    i = int(2 * (z[5] - 430))
    best = 100.0
    for j in range(i - 14, i + 25):
        for k in (8, 10):
            dx = table[j, k] - z[0]
            dy = table[j, k + 1] - z[1]
            u = max(0.0, abs(dx * c + dy * h - p[1] / 2) - p[2] / 2)
            v = max(0.0, abs(dy * c - dx * h) - p[3] / 2)
            best = min(best, u * u + v * v)
    return sqrt(best) - MARGIN


@njit(cache=True)
def penalty(margin):
    return 1.5 * max(0.0, 1 - margin / 0.25) ** 2


def conditioned(model, scale):
    # Fold the episode constant into both affine biases for the locked M4 driver.
    basis, w, ref = model
    if ref or not 0.90 <= scale <= 1.06:
        raise ValueError("Unsupported policy or grip")
    basis, w = basis.copy(), w.copy()
    basis[:, -1] += grip_feature(scale) * basis[:, 10]
    w[-1] += grip_feature(scale) * w[10]
    return basis, w * authority(scale), False


@contextmanager
def calibrated(sim, scale):
    # Apply grip once to both command and integration. M4 plant scale must then be 1.
    original = sim.env.p
    sim.env.p = original.copy()
    sim.env.p[8] *= scale
    try:
        yield
    finally:
        sim.env.p = original


def evaluate(sim, case, model):
    scale = case["grip_scale"]
    with calibrated(sim, scale):
        return sim.score({**case, "grip_scale": 1.0}, conditioned(model, scale))
