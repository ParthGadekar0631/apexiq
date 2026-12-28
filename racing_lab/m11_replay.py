"""Continuous replay with tyre response and pressure state."""

import numpy as np
import shapely as geo
from numba import njit

from .m3_env import observe
from .m3_train import features
from .m4_replay import bodies, plane, project
from .m7_policy import authority, grip_feature
from .m8_design import PROFILES, surface
from .m8_estimate import conservative
from .m10_design import disturbances
from .m10_track import ENTRY, EXIT
from .m11_physics import STIFFNESS, control, limits, step

MODES = ("aware", "coast", "live", "clean", "noisy", "stress")


@njit(cache=True)
def estimate_grip(p, estimate, var, packet, coast):
    v, ax, ay, slip, pedal, missing = packet
    var = min(0.08**2, var + 0.0018**2)
    if missing:
        return estimate, var, False
    cap, _, loss = limits(p, v)
    if pedal < -0.42:
        measured = np.hypot((ax + loss) / (pedal * p[12]), ay) / cap
        if not 0.7 < measured < 1.26:
            return estimate, var, False
        residual = measured - estimate
        sigma = 0.008 + 0.45 / (-pedal * p[12] * cap)
    elif not coast and v > 55:
        # EKF linearization of lateral response at measured effective tyre slip.
        d = STIFFNESS * np.tan(abs(slip))
        u = d / (cap * estimate)
        f = np.tanh(u)
        slope = cap * (f - u * (1 - f * f))
        if slope < 3.0 or ay * slip <= 0:
            return estimate, var, False
        residual = (abs(ay) - cap * estimate * f) / slope
        sigma = 0.55 / slope
    else:
        return estimate, var, False
    if abs(residual) > max(0.04, 2 * sigma):
        var = max(var, 0.014**2)
    gain = min(0.3, var / (var + sigma * sigma))
    return max(0.9, min(1.06, estimate + gain * residual)), (1 - gain) * var, True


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
    bias = 0.0
    samples = 0
    slip = pressure = 0.0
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
            z[6], z[7] = control(table, controller, z, a, b)
        nx, ny, heading, speed, delta, slip, pressure, applied, ay = step(
            plant, x, y, yaw, v, steer, z[6], z[7], slip, pressure
        )
        packets[i, 0] = v + noise[i, 0]
        packets[i, 1] = (speed - v) * 100 + noise[i, 1]
        packets[i, 2] = ay + noise[i, 2]
        packets[i, 3] = slip + 0.25 * noise[i, 3]
        packets[i, 4] = applied
        packets[i, 5] = noise[i, 4]
        received = i >= delay and not packets[i - delay, 5]
        log[i, 0] = truth
        log[i, 1] = estimate if mode not in (0, 2) else used
        log[i, 2] = used
        log[i, 3] = variance**0.5 if mode not in (0, 2) else 0.0
        log[i, 4] = received
        if i >= delay and mode not in (0, 2):
            packet = packets[i - delay].copy()
            # Near zero lateral load the linearized force reveals combined sensor bias.
            if received and abs(packet[3]) < 0.006 and packet[0] > 55:
                samples += 1
                bias += (packet[2] - STIFFNESS * np.tan(packet[3]) - bias) / samples
            if samples >= 60:
                packet[2] -= bias
            estimate, variance, active = estimate_grip(p, estimate, variance, packet, mode == 1)
            log[i, 5] = active
        end = project(s, nx, ny, knots, coef, gates)
        z[:6] = np.array([nx, ny, heading, speed, delta, end])
        trace[i + 1] = z[:8]
        trace[i + 1, 7] = applied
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
    noise, delay = disturbances(case["noise_seed"], "noisy" if mode == "coast" else mode)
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
