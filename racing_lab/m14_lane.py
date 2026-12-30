"""Guided pit route on the right of the M13 main straight. SI units."""

import numpy as np
from numba import njit

from .m12_tyre import advance, factor
from .m13_race import burn

ENTRY_S, LIMIT_IN, BOX, LIMIT_OUT, MERGE = 5440.0, 5650.0, 5850.0, 6070.0, 6230.0
LIMIT = 80 / 3.6
SERVICE = 2.9
# Soft, medium, hard. Relative peak grip, relative wear rate, target temperature.
TYRES = np.array([[1.016, 1.23, 92.0], [1.0, 0.62, 94.0], [0.988, 0.46, 98.0]])


@njit(cache=True)
def traction(c, temp, wear):
    return TYRES[c, 0] * factor(temp + 94.0 - TYRES[c, 2], wear)


@njit(cache=True)
def tread(c, temp, wear, v, slip, ay, pedal, road):
    temp, aged = advance(temp, wear, v, slip, ay, pedal, road)
    return temp - 0.00003 * (temp - road), min(1.0, wear + (aged - wear) * TYRES[c, 1])


def route(sim):
    s = np.arange(ENTRY_S, MERGE + 0.25, 0.5)
    xy = sim.center(s)
    t = sim.center(s, 1)
    right = np.column_stack([t[:, 1], -t[:, 0]]) / np.linalg.norm(t, axis=1)[:, None]

    def smooth(x):
        u = np.clip(x, 0, 1)
        return u**3 * (10 - 15 * u + 6 * u * u)

    offset = 17 * smooth((s - ENTRY_S) / 200) * smooth((MERGE - s) / 160)
    fast = xy + right * offset[:, None]
    line = fast + right * (5 * smooth(1 - abs(s - BOX) / 42))[:, None]
    return np.column_stack([s, line, fast, right])


@njit(cache=True)
def visit(path, frames, n, z, clock, temp, wear, fuel, old, new, road):
    # Follow the surveyed direction of the straight with a modeled box pull-in.
    size = len(path)
    xy = path[:, 1:3].copy()
    # Blend measured approach position and heading over the first 50 metres.
    for j in range(100):
        u = j / 100.0
        for d in range(2):
            tangent = np.cos(z[2]) if d == 0 else np.sin(z[2])
            xy[j, d] += (z[d] - path[0, d + 1]) * (1 - u) ** 2 * (1 + 2 * u) + 50 * u * (
                1 - u
            ) ** 2 * (tangent - 2 * (path[1, d + 1] - path[0, d + 1]))
    ds = np.hypot(np.diff(xy[:, 0].copy()), np.diff(xy[:, 1].copy()))
    yaw = np.unwrap(np.arctan2(np.diff(xy[:, 1].copy()), np.diff(xy[:, 0].copy())))
    yaw += round((z[2] - yaw[0]) / (2 * np.pi)) * 2 * np.pi
    v = np.empty(size)
    for j in range(size):
        s = path[j, 0]
        v[j] = LIMIT if LIMIT_IN <= s <= LIMIT_OUT else 95.0
        if s == BOX:
            v[j] = 0.0
        if 0 < j < size - 1:
            k = abs(yaw[j] - yaw[j - 1]) / ds[j]
            v[j] = min(v[j], np.sqrt(16.0 / max(k, 1e-8)))
    for j in range(size - 2, -1, -1):
        brake = 23.0 if path[j, 0] < LIMIT_IN else 11.0
        v[j] = min(v[j], np.sqrt(v[j + 1] ** 2 + 2 * brake * ds[j]))
    if z[3] > v[0] + 0.01:
        raise ValueError("Infeasible pit approach")
    v[0] = z[3]
    compound = old
    for j in range(size - 1):
        accel = min(9.0, 680.0 / max(1.0, v[j]))
        v[j + 1] = min(v[j + 1], np.sqrt(v[j] ** 2 + 2 * accel * ds[j]))
        dt = 2 * ds[j] / (v[j] + v[j + 1])
        a = (v[j + 1] - v[j]) / dt
        pedal = min(1.0, max(-1.0, a / (accel if a > 0 else 23.0) + 0.035))
        s = path[j, 0]
        k = (yaw[j] - yaw[max(0, j - 1)]) / ds[j]
        phase = 1 if s < LIMIT_IN else 2 if s < LIMIT_OUT else 4
        if s == BOX:
            frames[n] = np.array(
                [clock, s, xy[j, 0], xy[j, 1], yaw[j], 0.0, 0.0, 0.0, temp, wear, fuel, old, 3]
            )
            n += 1
            clock += SERVICE
            fuel -= SERVICE * 0.002
            compound = new
            temp, wear = 82.0, 0.0
        if j % 4 == 0 or v[j] < 6:
            frames[n] = np.array(
                [
                    clock,
                    s,
                    xy[j, 0],
                    xy[j, 1],
                    yaw[j],
                    v[j],
                    np.arctan(3.6 * k),
                    pedal,
                    temp,
                    wear,
                    fuel,
                    compound,
                    phase,
                ]
            )
            n += 1
        # Integrate partial timesteps as well as whole ticks.
        ticks = max(1, int(np.ceil(dt * 100)))
        for tick in range(ticks):
            speed = v[j] + a * dt * (tick + 0.5) / ticks
            t, w = tread(compound, temp, wear, speed, 0.0, speed**2 * k, pedal, road)
            temp += (t - temp) * dt * 100 / ticks
            wear += (w - wear) * dt * 100 / ticks
        fuel -= burn(pedal) * dt * 100
        clock += dt
    z[:8] = np.array([xy[-1, 0], xy[-1, 1], yaw[-1], v[-1], 0.0, MERGE, 0.0, 1.0])
    return n, clock, temp, wear, fuel
