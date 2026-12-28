"""Continuous replay with paired filter inputs."""

import numpy as np
import shapely as geo
from numba import njit

from .m3_env import command, integrate, observe
from .m3_train import features
from .m4_replay import bodies, plane, project
from .m7_policy import authority, grip_feature
from .m8_design import PROFILES, surface
from .m8_estimate import conservative, update
from .m10_design import MODES, disturbances
from .m10_track import ENTRY, EXIT


@njit(cache=True)
def filtered(p, estimate, variance, packet):
    # Weak braking amplifies IMU noise via division by pedal fraction.
    # Limit late low-SNR corrections before long power-limited stretches.
    value, var, active = update(p, estimate, variance, packet)
    if not active:
        return value, var, False
    pedal = packet[4]
    if (-0.42 < pedal < -0.16) or (
        pedal >= -0.16
        and abs(np.tan(packet[3])) * packet[0] ** 2 / p[1]
        < abs(packet[2]) + 3.0 + 0.0045 * packet[0] ** 2 / p[1]
    ):
        return estimate, min(0.08**2, variance + 0.003**2), False
    # Smooth steady measurements, retain fast response to steps and reacquisition.
    if variance < 0.025**2 and abs(value - estimate) < 0.025:
        return estimate + 0.22 * (value - estimate), var, True
    return value, var, True


@njit(cache=True)
def drive(z, table, p, gates, knots, coef, basis, w, profile, mode, noise, delay):
    plant = p.copy()
    controller = p.copy()
    trace = np.empty((6001, 8))
    trace[0] = z[:8]
    times = np.zeros(len(gates))
    gate = 1
    log = np.zeros((6000, 6))
    packets = np.zeros((6000, 6))
    estimate, variance = 0.98, 0.06**2
    used = 0.98
    for i in range(6000):
        x, y, yaw, v, steer, s = z[:6]
        truth = surface(s, *profile)
        plant[8] = p[8] * truth
        if i % 5 == 0:
            if mode in (0, 2):
                used = truth
            else:
                used = conservative(estimate, variance)
            controller[8] = p[8] * used
            a = b = 0.0
            if mode >= 1:
                obs = observe(table, z, False)
                obs[8] = (s - ENTRY) / (EXIT - ENTRY)
                obs[10] = grip_feature(used)
                latent = features(obs, basis) @ w
                a, b = np.tanh(authority(used) * latent[:2])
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
        log[i, 1] = estimate if mode not in (0, 2) else used
        log[i, 2] = used
        log[i, 3] = variance**0.5 if mode not in (0, 2) else 0.0
        log[i, 4] = received
        if i >= delay and mode not in (0, 2):
            packet = packets[i - delay]
            if mode == 1:
                estimate, variance, active = update(p, estimate, variance, packet)
            else:
                estimate, variance, active = filtered(p, estimate, variance, packet)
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
            if gate == len(gates):
                return trace[: i + 2], times, log[: i + 1], 0
    return trace, times, log[: i + 1], 3


def simulate(sim, case, model, mode):
    env = sim
    z = env.initial.copy()
    z[0] -= case["lateral_m"] * np.sin(z[2])
    z[1] += case["lateral_m"] * np.cos(z[2])
    z[3] += case["speed_delta_mps"]
    spline = env.track.center
    profile = (PROFILES.index(case["profile"]), case["start"], case["target"], case["onset"])
    noise, delay = disturbances(case["noise_seed"], mode)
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
        noise,
        delay,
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


def result(run, case):
    trace, times, log, dist, reason = run
    s = trace[:-1, 5]
    row = {
        "valid": not reason,
        "reason": reason,
        "seconds": None if reason else times[-1],
        "failure_m": trace[-2, 5] if reason else None,
        "clearance_m": float(dist.min()),
    }
    for key, t in zip(
        ("t1_s", "t2_s", "join_s", "curva_s", "t4_s", "t5_s"), times[1:-1], strict=True
    ):
        row[key] = t if t > 0 and (not reason or t <= (len(trace) - 2) * 0.01) else None
    for name, lo, hi in (("fast", 1200, 1800), ("curva", 1200, 1800), ("roggia", 1950, 2250)):
        mask = (s >= lo) & (s <= hi)
        # No credit for an unobserved part of a window.
        if name == "fast":
            mask &= trace[:-1, 3] >= 70
        complete = s[-1] >= hi and mask.any()
        for key, values in (("mae", log[:, 1]), ("hold", case["start"]), ("applied", log[:, 2])):
            row[f"{name}_{key}"] = (
                float(np.abs(log[:, 0] - values)[mask].mean()) if complete else None
            )
    return row
