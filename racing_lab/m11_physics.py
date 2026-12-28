"""Reduced single-track model. SI units, 100 Hz, positive lateral force to the left."""

from math import atan, atanh, cos, exp, sin, sqrt, tan, tanh

import numpy as np
from numba import njit
from scipy.ndimage import maximum_filter1d

from .m3_env import command

STIFFNESS = 420.0
RELAXATION_M = 0.55


@njit(cache=True)
def limits(p, v):
    q = 0.5 * p[7] * v * v / p[0]
    # Total normal load raises grip sublinearly. Include induced drag and rolling loss.
    load = 1 + p[6] * q / 9.81
    cap = p[8] * 9.81 * load**0.90
    resistance = q * (p[5] + 0.016 * p[6] ** 2) + 0.012 * 9.81 * load
    return cap, min(p[4] / (p[0] * max(v, 1.0)), p[11] * cap), resistance


@njit(cache=True)
def forces(p, v, slip, pedal):
    cap, drive, loss = limits(p, v)
    ay = cap * tanh(STIFFNESS * tan(slip) / cap)
    remaining = sqrt(max(0.0, cap * cap - ay * ay))
    ax = pedal * (remaining * p[12] if pedal < 0 else min(remaining, drive)) - loss
    return ax, ay


@njit(cache=True)
def step(p, x, y, yaw, v, steer, cmd, pedal, slip, pressure):
    delta = steer + max(-p[10] * 0.01, min(p[10] * 0.01, cmd - steer))
    # Effective slip follows the unsaturated bicycle demand over a relaxation length.
    goal = atan(tan((steer + delta) * 0.5) * v * v / (p[1] * STIFFNESS))
    slip += (goal - slip) * (1 - exp(-v * 0.01 / RELAXATION_M))
    demand = max(0.0, -pedal)
    pressure += (demand - pressure) * (1 - exp(-0.01 / (0.038 if demand > pressure else 0.024)))
    applied = -pressure if pressure > 0.005 else max(0.0, pedal)
    ax, ay = forces(p, v, slip, applied)
    speed = max(0.0, v + ax * 0.01)
    ds = (v + speed) * 0.005
    turn = ds * ay / max(1.0, v * v)
    return (
        x + ds * cos(yaw + turn / 2),
        y + ds * sin(yaw + turn / 2),
        yaw + turn,
        speed,
        delta,
        slip,
        pressure,
        applied,
        ay,
    )


@njit(cache=True)
def control(table, p, z, a, b):
    steer, pedal = command(table, p, z, a, b)
    v = z[3]
    cap, _, _ = limits(p, v)
    # Invert the soft tyre curve for the pure-pursuit request, keeping steering rate limits.
    demand = tan(steer) * v * v / p[1]
    ratio = max(-0.998, min(0.998, demand / cap))
    cmd = atan(atanh(ratio) * cap * p[1] / max(1.0, v * v))
    return max(-p[9], min(p[9], cmd)), pedal


@njit(cache=True)
def envelope(p, k, ds):
    speeds = np.empty(len(k))
    for i in range(len(k)):
        lo, hi = 0.0, 96.0
        for _ in range(14):
            mid = (lo + hi) * 0.5
            if mid * mid * k[i] > 0.84 * limits(p, mid)[0]:
                hi = mid
            else:
                lo = mid
        speeds[i] = lo
    for i in range(len(k) - 2, -1, -1):
        v = speeds[i + 1]
        cap, _, loss = limits(p, v)
        decel = p[12] * 0.91 * sqrt(max(0.0, cap**2 - (v * v * k[i + 1]) ** 2)) + loss
        speeds[i] = min(speeds[i], sqrt(v * v + 2 * decel * ds[i]))
    for i in range(1, len(k)):
        v = speeds[i - 1]
        cap, drive, loss = limits(p, v)
        acc = min(drive, sqrt(max(0.0, cap**2 - (v * v * k[i - 1]) ** 2))) - loss
        speeds[i] = min(speeds[i], sqrt(max(1.0, v * v + 2 * acc * ds[i - 1])))
    return speeds


def configure(sim, drag, lift, brake):
    if not (0.5 <= drag <= 2 and 1.5 <= lift <= 4 and 0.6 <= brake <= 1):
        raise ValueError("Invalid calibration")
    sim.p = np.r_[sim.p[:12], brake]
    sim.p[5:7] = drag, lift
    k = maximum_filter1d(abs(sim.table[:, 3]), 13, origin=-6)
    ds = np.linalg.norm(np.diff(sim.table[:, :2], axis=0), axis=1)
    sim.table[:, 2] = envelope(sim.p, k, ds)
