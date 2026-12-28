"""Dynamic M2 plant with separate measurement, estimation and M7 control paths."""

import numpy as np
import shapely as geo
from numba import njit

from .m3_env import command, integrate
from .m4_replay import bodies, plane, project
from .m7_policy import inputs
from .m8_design import MODES, PROFILES, disturbances, surface
from .m8_estimate import conservative, update


@njit(cache=True)
def drive(z, table, p, gates, knots, coef, basis, w, profile, mode, noise, delay):
    plant = p.copy()
    controller = p.copy()
    trace = np.empty((3001, 8))
    trace[0] = z[:8]
    times = np.zeros(4)
    gate = 1
    log = np.zeros((3000, 6))
    packets = np.zeros((3000, 6))
    estimate, variance = 0.98, 0.06**2
    used = 0.98
    for i in range(3000):
        x, y, yaw, v, steer, s = z[:6]
        truth = surface(s, *profile)
        plant[8] = p[8] * truth
        if i % 5 == 0:
            if mode == 0:
                used = profile[1]
            elif mode == 1:
                used = truth
            else:
                used = conservative(estimate, variance)
            controller[8] = p[8] * used
            a, b = np.tanh((inputs(table, z, basis, used) @ w)[:2])
            z[6], z[7] = command(table, controller, z, a, b)
        nx, ny, heading, speed, delta = integrate(plant, x, y, yaw, v, steer, z[6], z[7])
        packets[i, 0] = v + noise[i, 0]
        packets[i, 1] = (speed - v) * 100 + noise[i, 1]
        packets[i, 2] = (heading - yaw) * 100 * v + noise[i, 2]
        packets[i, 3] = (steer + delta) * 0.5 + noise[i, 3]
        packets[i, 4] = z[7]
        packets[i, 5] = noise[i, 4]
        received = i >= delay and not packets[i - delay, 5]
        log[i, 0] = truth
        log[i, 1] = estimate if mode >= 2 else used
        log[i, 2] = used
        log[i, 3] = variance**0.5 if mode >= 2 else 0.0
        log[i, 4] = received
        if i >= delay and mode >= 2:
            estimate, variance, active = update(p, estimate, variance, packets[i - delay])
            log[i, 5] = active
        end = project(s, nx, ny, knots, coef, gates)
        z[:6] = np.array([nx, ny, heading, speed, delta, end])
        trace[i + 1] = z[:8]
        if not 0 <= end - s <= 2:
            return trace[: i + 2], times, log[: i + 1], 1
        station = gates[gate]
        if end >= station:
            before = plane(station, x, y, knots, coef)
            after = plane(station, nx, ny, knots, coef)
            if before > 1e-6 or after < -1e-6 or after <= before:
                return trace[: i + 2], times, log[: i + 1], 2
            fraction = min(1.0, max(0.0, -before / (after - before)))
            times[gate] = (i + fraction) * 0.01
            gate += 1
            if gate == 4:
                return trace[: i + 2], times, log[: i + 1], 0
    return trace, times, log[: i + 1], 3


def simulate(sim, case, model, mode):
    env = sim.env
    z = env.initial.copy()
    z[0] -= case["lateral_m"] * np.sin(z[2])
    z[1] += case["lateral_m"] * np.cos(z[2])
    z[3] += case["speed_delta_mps"]
    spline = env.track.center
    profile = (PROFILES.index(case["profile"]), case["start"], case["target"], case["onset"])
    trace, times, log, status = drive(
        z,
        env.table,
        env.p,
        env.gates,
        spline.x,
        spline.c,
        *model[:2],
        profile,
        MODES.index(mode),
        *disturbances(case["noise_seed"], mode),
    )
    areas = bodies(trace, env.p)
    failed = np.flatnonzero(~geo.covers(sim.road, areas))
    if len(failed):
        n = int(failed[0]) + 1
        trace, areas, log = trace[: n + 1], areas[:n], log[:n]
        status = 4
    ix, dist = sim.tree.query_nearest(areas, return_distance=True, all_matches=False)
    dist = dist[np.argsort(ix[0])]
    if status == 4:
        dist[-1] = 0.0
    reason = ("", "progress", "gate", "timeout", "boundary")[status]
    return trace, times, log, dist, reason


def result(run):
    trace, times, log, dist, reason = run
    window = (trace[:-1, 5] >= 800) & (trace[:-1, 5] <= 1000)
    err = np.abs(log[:, 0] - log[:, 1])
    return {
        "valid": not reason,
        "reason": reason,
        "seconds": None if reason else times[-1],
        "failure_m": trace[-2, 5] if reason else None,
        "clearance_m": float(dist.min()),
        "mae": float(err.mean()),
        "window_mae": float(err[window].mean()) if window.any() else None,
        "used_mae": float(np.abs(log[:, 0] - log[:, 2]).mean()),
        "updates": int(log[:, 5].sum()),
        "missing": int((1 - log[:, 4]).sum()),
    }
