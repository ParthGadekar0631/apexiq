"""Continuous replay with tyre response and pressure state."""

import numpy as np
import shapely as geo
from numba import njit

from .m3_env import at, clear, observe
from .m3_train import DIM, features
from .m4_replay import bodies, plane, project
from .m7_policy import authority, clearance, grip_feature
from .m8_design import surface
from .m8_estimate import conservative
from .m10_design import disturbances
from .m11_physics import STIFFNESS, control, step
from .m11_replay import estimate_grip
from .m12_track import ENTRY, EXIT
from .m12_tyre import advance, factor

SIZE = DIM + 4


def warm(model):
    basis, w, _ = model
    weights = np.zeros((SIZE, 3))
    weights[:DIM, :2] = w[:, :2]
    return basis, weights


@njit(cache=True)
def drive(
    z,
    table,
    p,
    gates,
    knots,
    coef,
    basis,
    w,
    profile,
    tyre,
    noise,
    delay,
    exploration,
    inputs,
    rewards,
):
    plant = p.copy()
    controller = p.copy()
    trace = np.empty((6001, 8))
    trace[0] = z[:8]
    times = np.zeros(len(gates))
    gate = 1
    temp, wear, road = tyre
    log = np.zeros((6000, 9))
    packets = np.zeros((6000, 6))
    estimate, variance = 0.98, 0.06**2
    bias = 0.0
    samples = 0
    slip = pressure = 0.0
    used = 0.98
    for i in range(6000):
        x, y, yaw, v, steer, s = z[:6]
        truth = surface(s, *profile) * factor(temp, wear)
        plant[8] = p[8] * truth
        j = i // 5
        if i % 5 == 0:
            used = conservative(estimate, variance)
            controller[8] = p[8] * used
            obs = observe(table, z, False)
            obs[8] = min(1.0, (s - ENTRY) / (2400.0 - ENTRY))
            obs[10] = grip_feature(used)
            xj = inputs[j]
            xj[:DIM] = features(obs, basis)
            xj[DIM:] = np.array(
                [
                    (temp - 94.0) / 25.0,
                    wear * 2.0,
                    max(0.0, s - 2400.0) / (EXIT - 2400.0),
                    (s - ENTRY) / (EXIT - ENTRY),
                ]
            )
            xj *= authority(used)
            latent = xj @ w
            a, b = np.tanh(latent[:2] + exploration[j])
            z[6], z[7] = control(table, controller, z, a, b)
            rewards[j] = -0.002 * max(0.0, 1 - clearance(table, p, z) / 0.24) ** 2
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
        log[i, 1] = estimate
        log[i, 2] = used
        log[i, 3] = variance**0.5
        log[i, 4] = received
        log[i, 6] = temp
        log[i, 7] = wear
        log[i, 8] = factor(temp, wear)
        temp, wear = advance(temp, wear, v, slip, ay, applied, road)
        if i >= delay:
            packet = packets[i - delay].copy()
            # Near zero lateral load the linearized force reveals combined sensor bias.
            if received and abs(packet[3]) < 0.006 and packet[0] > 55:
                samples += 1
                bias += (packet[2] - STIFFNESS * np.tan(packet[3]) - bias) / samples
            if samples >= 60:
                packet[2] -= bias
            estimate, variance, active = estimate_grip(p, estimate, variance, packet, False)
            log[i, 5] = active
        end = project(s, nx, ny, knots, coef, gates)
        z[:6] = np.array([nx, ny, heading, speed, delta, end])
        trace[i + 1] = z[:8]
        trace[i + 1, 7] = applied
        if not 0 <= end - s <= 2:
            return trace[: i + 2], times, log[: i + 1], 1
        rewards[j] += (min(end, EXIT) - s) / max(8.0, at(table, s, 2)) - 0.01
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
            return trace[: i + 2], times, log[: i + 1], 4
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


def rollout(sim, case, model, exploration=None, mode="noisy"):
    env = sim
    z = env.initial.copy()
    z[0] -= case["lateral_m"] * np.sin(z[2])
    z[1] += case["lateral_m"] * np.cos(z[2])
    z[3] += case["speed_delta_mps"]
    spline = env.track.center
    profile = (1, case["start"], case["target"], case["onset"])
    noise, delay = disturbances(case["noise_seed"], mode)
    inputs = np.empty((1200, SIZE))
    rewards = np.zeros(1200)
    if exploration is None:
        exploration = np.zeros((1200, 2))
    trace, times, log, status = drive(
        z,
        env.table,
        env.p,
        env.gates,
        spline.x,
        spline.c,
        *model[:2],
        profile,
        (case["temp"], case["wear"], case["road"]),
        noise,
        delay,
        exploration,
        inputs,
        rewards,
    )
    n = (len(log) + 4) // 5
    rewards[n - 1] += -3.0 if status else 0.01 * len(log) - times[-1]
    return trace, times, log, status, inputs[:n], rewards[:n]


def simulate(sim, case, model, mode="noisy"):
    trace, times, log, status, _, _ = rollout(sim, case, model, mode=mode)
    areas = bodies(trace, sim.p)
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
