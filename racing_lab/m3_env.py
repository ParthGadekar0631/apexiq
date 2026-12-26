"""Gymnasium residual steering and signed pedal environment for the M2 chicane."""

import csv
from math import atan, atan2, cos, sin, sqrt, tan

import gymnasium as gym
import numpy as np
from numba import njit

from .m1_source import ROOT
from .m2_physics import Vehicle
from .m2_track import ENTRY, EXIT, Track, source
from .m3_line import plan


# Parameter order is shared by the planner and the compiled M2 integrator.
def parameters(car):
    return np.array(
        [
            car.mass,
            car.wheelbase,
            car.length,
            car.width,
            car.power,
            car.drag_area,
            car.lift_area,
            car.density,
            car.mu,
            car.steer_limit,
            car.steer_rate,
            car.drive_fraction,
        ]
    )


def build(track, optimized=True):
    path = plan(track, optimized)
    s = track.stations
    xy = track.center(s)
    tangent = track.center(s, 1)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    with (ROOT.parent / "docs/racing-lab/m2/profiles.csv").open() as f:
        # Only the training median is exposed, never the held-out columns.
        train = [
            (float(r["station_m"]), float(r["train_p50_kmh"]) / 3.6) for r in csv.DictReader(f)
        ]
    ref = np.interp(s, *zip(*train, strict=True))
    return np.ascontiguousarray(np.column_stack([path, xy, tangent, track.left, track.right, ref]))


@njit(cache=True)
def at(table, s, j):
    u = min(len(table) - 1.000001, max(0.0, 2 * (s - 430)))
    i = int(u)
    return table[i, j] + (u - i) * (table[i + 1, j] - table[i, j])


@njit(cache=True)
def limits(p, v):
    q = 0.5 * p[7] * v * v / p[0]
    grip = p[8] * (9.81 + p[6] * q)
    return grip, min(p[4] / (p[0] * max(v, 1.0)), p[11] * grip), p[5] * q


@njit(cache=True)
def command(table, p, z, a, b):
    x, y, yaw, v, _, s = z[:6]
    goal = s + max(11.0, v * 0.2)
    dx = at(table, goal, 0) - x
    dy = at(table, goal, 1) - y
    steer = atan(2 * p[1] * (dy * cos(yaw) - dx * sin(yaw)) / max(dx * dx + dy * dy, 1e-9))
    grip, drive, drag = limits(p, v)
    force = (at(table, s + 0.1 * v, 2) - v) * 10 + drag
    # Steering authority falls with speed. Keep both residuals continuous.
    steer += a * min(0.11, 50 / (v * v + 1))
    pedal = force / (drive if force > 0 else grip) + 0.45 * b
    return max(-p[9], min(p[9], steer)), max(-1.0, min(1.0, pedal))


@njit(cache=True)
def integrate(p, x, y, yaw, v, steer, cmd, pedal):
    delta = steer + max(-p[10] * 0.01, min(p[10] * 0.01, cmd - steer))
    grip, drive, drag = limits(p, v)
    cap = grip / max(v * v, 1e-9)
    k = max(-cap, min(cap, tan(0.5 * (steer + delta)) / p[1]))
    available = sqrt(max(0.0, grip * grip - (v * v * k) ** 2))
    speed = max(
        0.0, v + 0.01 * (pedal * (available if pedal < 0 else min(drive, available)) - drag)
    )
    ds = (v + speed) * 0.005
    angle = ds * k
    return (
        x + ds * cos(yaw + angle * 0.5),
        y + ds * sin(yaw + angle * 0.5),
        yaw + angle,
        speed,
        delta,
    )


@njit(cache=True)
def clear(table, p, x, y, yaw, s, travel, turn):
    # Conservative swept box around the midpoint pose. Reject any nearby edge
    # intersecting the box by separating axes (box axes and segment normal).
    c, h = cos(yaw), sin(yaw)
    x += p[1] * 0.5 * c
    y += p[1] * 0.5 * h
    pad = 0.21 + 2.5 * abs(turn)
    length = p[2] * 0.5 + pad + travel * 0.5
    width = p[3] * 0.5 + pad
    start = int(2 * (s - 430))
    for col in (8, 10):
        u = 0.0
        w = 0.0
        for i in range(start - 14, start + 25):
            dx = table[i, col] - x
            dy = table[i, col + 1] - y
            a = c * dx + h * dy
            b = c * dy - h * dx
            if (
                i > start - 14
                and abs(a + u) <= 2 * length + abs(a - u)
                and abs(b + w) <= 2 * width + abs(b - w)
                and abs(a * w - b * u) <= length * abs(b - w) + width * abs(a - u)
            ):
                return False
            u, w = a, b
    return True


@njit(cache=True)
def advance(table, p, z, a, b, gates):
    # z = x,y,yaw,speed,steer,station,last steer command,last pedal,time,next gate
    x, y, yaw, v, steer, s = z[:6]
    cmd, pedal = command(table, p, z, a, b)
    penalty = 0.003 * ((cmd - z[6]) ** 2 * 100 + (pedal - z[7]) ** 2)
    start = s
    t = z[8]
    idx = int(z[9])
    status = 0
    for _ in range(5):
        nx, ny, heading, speed, delta = integrate(p, x, y, yaw, v, steer, cmd, pedal)
        end = s
        for _j in range(3):
            end += (nx - at(table, end, 4)) * at(table, end, 6) + (ny - at(table, end, 5)) * at(
                table, end, 7
            )
        t += 0.01
        if not 0 <= end - s <= 2 or not clear(
            table,
            p,
            (nx + x) / 2,
            (ny + y) / 2,
            (heading + yaw) / 2,
            s,
            (speed + v) * 0.005,
            heading - yaw,
        ):
            status = -1
            break
        if end >= gates[idx]:
            if idx == 3:
                t -= 0.01 * (end - EXIT) / (end - s)
                status = 1
            idx += 1
        x, y, yaw, v, steer, s = nx, ny, heading, speed, delta, end
        if status:
            break
    if status == 0 and t >= 29.99999:
        status = -2
    reward = 0.02 * (min(s, EXIT) - start) - (t - z[8]) - penalty
    if status:
        reward += 3 if status == 1 else -10
    z[0], z[1], z[2], z[3], z[4], z[5] = x, y, yaw, v, steer, s
    z[6], z[7], z[8], z[9] = cmd, pedal, t, idx
    return reward, status


OBS = 17


@njit(cache=True)
def observe(table, z, reference):
    x, y, yaw, v, steer, s = z[:6]
    c, h = at(table, s, 6), at(table, s, 7)
    offset = (y - at(table, s, 5)) * c - (x - at(table, s, 4)) * h
    left = (at(table, s, 9) - y) * c - (at(table, s, 8) - x) * h
    right = (x - at(table, s, 10)) * -h + (y - at(table, s, 11)) * c
    o = np.empty(OBS)
    o[0] = v / 100
    o[1] = sin(yaw - atan2(h, c))
    o[2] = offset / 5
    o[3], o[4] = (left - 1.2) / 6, (right - 1.2) / 6
    o[5], o[6], o[7] = steer / 0.48, z[6] / 0.48, z[7]
    o[8] = (s - ENTRY) / (EXIT - ENTRY)
    o[9] = (at(table, s, 2) - v) / 20
    o[10] = (at(table, s, 12) - v) / 20 if reference else 0.0
    for i in range(6):
        o[11 + i] = 10 * at(table, s + (0.0, 6.0, 14.0, 30.0, 70.0, 140.0)[i], 3)
    return np.maximum(-1.0, np.minimum(1.0, o))


class Chicane(gym.Env):
    def __init__(self, reference=False, track=None, optimized=True):
        self.track = track or Track(source())
        self.table = build(self.track, optimized)
        self.p = parameters(Vehicle())
        self.gates = np.array(self.track.gates)
        self.reference = reference
        self.action_space = gym.spaces.Box(-1.0, 1.0, (2,), dtype=np.float32)
        self.observation_space = gym.spaces.Box(-1.0, 1.0, (OBS,), dtype=np.float32)
        self.initial = np.array(
            [
                *self.track.center(ENTRY),
                atan2(*self.track.center(ENTRY, 1)[::-1]),
                at(self.table, ENTRY, 12),
                0.0,
                ENTRY,
                0.0,
                0.0,
                0.0,
                1.0,
            ]
        )
        self.done = True

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.z = self.initial.copy()
        self.done = False
        return observe(self.table, self.z, self.reference).astype(np.float32), {}

    def step(self, action):
        if self.done:
            raise RuntimeError("Reset before stepping")
        if not self.action_space.contains(np.asarray(action, dtype=np.float32)):
            raise ValueError("Invalid action")
        reward, status = advance(
            self.table, self.p, self.z, float(action[0]), float(action[1]), self.gates
        )
        self.done = status != 0
        return (
            observe(self.table, self.z, self.reference).astype(np.float32),
            reward,
            status in (-1, 1),
            status == -2,
            {"valid": status == 1, "time_s": self.z[8], "gate": int(self.z[9])},
        )
