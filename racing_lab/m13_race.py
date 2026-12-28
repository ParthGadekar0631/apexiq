"""Continuous flying laps on the closed local Monza map."""

from types import SimpleNamespace

import numpy as np
from numba import njit
from scipy.interpolate import CubicSpline
from scipy.ndimage import maximum_filter1d

from .m2_track import source
from .m3_env import clear, observe
from .m3_line import plan
from .m3_train import DIM, features
from .m4_replay import plane, project
from .m7_policy import authority, grip_feature
from .m8_estimate import conservative
from .m11_physics import control, envelope, step
from .m11_replay import estimate_grip
from .m12_track import ENTRY, EXIT, Lesmo
from .m12_tyre import advance, factor

LAPS = 20
FUEL = 40.0
DRY = 798.0
LOSS = 22.0


class Circuit:
    def __init__(self):
        base = Lesmo()
        self.initial, self.p = base.initial, base.p
        data = source()
        points = base.track.center(base.track.center.x)
        length = base.track.center.x[-1] + np.linalg.norm(points[-1] - points[0])
        self.length = length
        knots = np.r_[base.track.center.x, length]
        loop = CubicSpline(knots, np.vstack([points, points[0]]), bc_type="periodic")
        s = np.arange(430.0, length + ENTRY + 155, 0.5)
        xy = loop(s)
        self.center = CubicSpline(s, xy)
        t = loop(s, 1)
        t /= np.linalg.norm(t, axis=1)[:, None]
        normal = np.column_stack((-t[:, 1], t[:, 0]))
        right, left = [np.interp(s % length, knots, np.r_[w, w[0]]) for w in data[:, 2:].T]
        path = xy.copy()
        cut = np.searchsorted(s, 2400.0)
        path[:cut] = base.table[:cut, :2]
        plan_xy = plan(SimpleNamespace(stations=s, center=lambda _: path), optimized=False)
        self.s = s
        self.table = np.column_stack(
            [
                plan_xy,
                xy,
                t,
                xy + normal * left[:, None],
                xy - normal * right[:, None],
                np.zeros(len(s)),
            ]
        )
        k = np.gradient(np.unwrap(np.arctan2(t[:, 1], t[:, 0])), s)
        turns = []
        for a, b, sign in [(3800, 4000, 1), (4000, 4100, -1), (4100, 4220, 1), (5060, 5200, -1)]:
            i = np.argmax(np.where((s > a) & (s < b), sign * k, -np.inf))
            if sign * k[i] < 0.005:
                raise ValueError("Missing turn")
            turns.append(s[i])
        self.gates = np.r_[base.gates, turns, ENTRY + length]
        self.k = maximum_filter1d(abs(self.table[:, 3]), 13, origin=-6)
        self.ds = np.linalg.norm(np.diff(path, axis=0), axis=1)


@njit(cache=True)
def burn(applied):
    return 0.01 * (0.002 + 0.025 * max(0.0, applied))


@njit(cache=True)
def should_stop(plan_lap, lap, laps, wear):
    if lap >= laps:
        return False
    if plan_lap == -1:
        return wear >= 0.43 and laps - lap >= 5
    return plan_lap == lap


@njit(cache=True)
def drive(z, table, p, gates, knots, coef, k, ds, basis, w, plan_lap, laps, fuel, temp, wear, road):
    plant = p.copy()
    controller = p.copy()
    estimate, variance = 0.98, 0.06**2
    slip = pressure = applied = 0.0
    packet = np.zeros(6)
    xj = np.empty(DIM + 4)
    clock = 0.0
    stopped = False
    length = gates[-1] - ENTRY
    frames = np.empty((laps * 1202, 11))
    n = 0
    times = np.zeros((laps, len(gates)))
    summary = np.zeros((laps, 6))
    for lap in range(laps):
        gate = 1
        # One speed plan per lap, based on current tread state and mass.
        controller[0] = DRY + fuel
        controller[8] = p[8] * factor(temp, wear)
        vplan = envelope(controller, k, ds)
        table[:-8, 2] = vplan[:-8] + np.clip((vplan[:-8] - 28) / 15, 0.0, 1.0) * np.minimum(
            0.0, vplan[8:] - vplan[:-8]
        )
        for i in range(12000):
            x, y, yaw, v, steer, s = z[:6]
            if i % 10 == 0:
                frames[n] = np.array([clock, s, x, y, yaw, v, steer, applied, temp, wear, fuel])
                n += 1
            plant[0] = controller[0] = DRY + fuel
            plant[8] = p[8] * 1.02 * factor(temp, wear)
            if i % 5 == 0:
                used = conservative(estimate, variance)
                controller[8] = p[8] * used
                obs = observe(table, z, False)
                obs[8] = min(1.0, (s - ENTRY) / (2400.0 - ENTRY))
                obs[10] = grip_feature(used)
                xj[:DIM] = features(obs, basis)
                xj[DIM] = (temp - 94.0) / 25.0
                xj[DIM + 1] = wear * 2
                xj[DIM + 2] = min(1.0, max(0.0, s - 2400.0) / (EXIT - 2400.0))
                xj[DIM + 3] = min(1.0, (s - ENTRY) / (EXIT - ENTRY))
                latent = (xj * authority(used)) @ w
                a, b = np.tanh(latent[:2])
                z[6], z[7] = control(table, controller, z, a, b)
            nx, ny, heading, speed, delta, slip, pressure, applied, ay = step(
                plant, x, y, yaw, v, steer, z[6], z[7], slip, pressure
            )
            fuel -= burn(applied)
            if fuel < 0.0:
                return "fuel", frames[:n], times, summary
            packet[:5] = np.array([v, (speed - v) * 100, ay, slip, applied])
            controller[8] = p[8]
            estimate, variance, _ = estimate_grip(controller, estimate, variance, packet, False)
            temp, wear = advance(temp, wear, v, slip, ay, applied, road)
            temp -= 0.01 * 0.003 * (temp - road)
            end = project(s, nx, ny, knots, coef, gates)
            if not 0 <= end - s <= 2:
                return "projection", frames[:n], times, summary
            if not clear(
                table,
                p,
                (x + nx) / 2,
                (y + ny) / 2,
                (heading + yaw) / 2,
                s,
                (speed + v) * 0.005,
                heading - yaw,
            ):
                return "boundary", frames[:n], times, summary
            z[:6] = np.array([nx, ny, heading, speed, delta, end])
            clock += 0.01
            station = gates[gate]
            if end >= station:
                before = plane(station, x, y, knots, coef)
                after = plane(station, nx, ny, knots, coef)
                if before > 1e-6 or after < -1e-6 or after <= before:
                    return "gate", frames[:n], times, summary
                cross = clock - 0.01 * after / (after - before)
                times[lap, gate] = cross
                gate += 1
                if gate == len(gates):
                    pit = not stopped and should_stop(plan_lap, lap + 1, laps, wear)
                    summary[lap] = np.array([cross, temp, wear, fuel, int(pit), float(n)])
                    frames[n] = np.array(
                        [clock, end, nx, ny, heading, speed, delta, applied, temp, wear, fuel]
                    )
                    n += 1
                    if pit:
                        clock += LOSS
                        stopped = True
                        temp, wear = 82.0, 0.0
                        estimate, variance = 0.98, 0.06**2
                    z[5] -= length
                    if lap + 1 < laps:
                        times[lap + 1, 0] = cross + LOSS * pit
                    break
        else:
            return "timeout", frames[:n], times, summary
    return "", frames[:n], times, summary


def race(sim, model, plan_lap, laps=LAPS, fuel=FUEL, temp=94.0, wear=0.14, road=35.0):
    if not (1 <= laps <= 60 and -1 <= plan_lap < laps and fuel > 0 and 0 <= wear <= 1):
        raise ValueError("Invalid stint")
    return drive(
        sim.initial.copy(),
        sim.table.copy(),
        sim.p,
        sim.gates,
        sim.center.x,
        sim.center.c,
        sim.k,
        sim.ds,
        *model,
        plan_lap,
        laps,
        fuel,
        temp,
        wear,
        road,
    )
