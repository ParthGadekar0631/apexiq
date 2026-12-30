"""53-lap dry Monza strategies, using the frozen M12 controller on M13 dynamics."""

import numpy as np
from numba import njit

from .m3_env import clear, observe
from .m3_train import DIM, features
from .m4_replay import plane, project
from .m7_policy import authority, grip_feature
from .m8_estimate import conservative
from .m11_physics import control, envelope, step
from .m11_replay import estimate_grip
from .m12_track import ENTRY, EXIT
from .m13_race import DRY, burn
from .m14_lane import ENTRY_S, MERGE, route, traction, tread, visit

LAPS = 53
FUEL = 105.0
PLANS = {
    "M24 H": ((1, "M"), (24, "H")),
    "M35 H": ((1, "M"), (35, "H")),
    "H40 S": ((1, "H"), (40, "S")),
    "M37 H": ((1, "M"), (37, "H")),
    "M45 S": ((1, "M"), (45, "S")),
    "H32 M": ((1, "H"), (32, "M")),
    "S13 M32 H": ((1, "S"), (13, "M"), (32, "H")),
}


def schedule(plan):
    if not plan or plan[0][0] != 1 or len({c for _, c in plan}) < 2:
        raise ValueError("Need start and at least two dry compounds")
    order = np.full(LAPS, -1, dtype=np.int64)
    last = 0
    for lap, tyre in plan:
        if not isinstance(lap, int) or not last < lap < LAPS or tyre not in ("S", "M", "H"):
            raise ValueError("Invalid stop or compound")
        order[lap - 1] = "SMH".index(tyre)
        last = lap
    return order


@njit(cache=True)
def drive(z, table, p, gates, knots, coef, k, ds, basis, w, path, order, fuel, temp, wear, road):
    plant = p.copy()
    controller = p.copy()
    estimate, variance = 0.98, 0.06**2
    slip = pressure = applied = 0.0
    packet = np.zeros(6)
    xj = np.empty(DIM + 4)
    clock = 0.0
    laps = LAPS
    compound = order[0]
    length = gates[-1] - ENTRY
    frames = np.empty((laps * 1700, 13))
    n = 0
    times = np.zeros((laps, len(gates)))
    summary = np.zeros((laps, 6))
    for lap in range(laps):
        gate = 1
        # One speed plan per lap, based on current tread state and mass.
        controller[0] = DRY + fuel
        controller[8] = p[8] * traction(compound, temp, wear)
        vplan = envelope(controller, k, ds)
        table[:-8, 2] = vplan[:-8] + np.clip((vplan[:-8] - 28) / 15, 0.0, 1.0) * np.minimum(
            0.0, vplan[8:] - vplan[:-8]
        )
        if lap > 0 and order[lap] >= 0:
            # Reserve braking distance before the branch on the Parabolica exit.
            for j in range(9660, 10030):
                remaining = max(0.0, ENTRY_S - (430.0 + 0.5 * j))
                table[j, 2] = min(table[j, 2], np.sqrt(50.0**2 + 2 * 15.0 * remaining))
        for i in range(12000):
            x, y, yaw, v, steer, s = z[:6]
            if order[lap] >= 0 and lap > 0 and ENTRY_S <= s < 5500:
                n, clock, temp, wear, fuel = visit(
                    path, frames, n, z, clock, temp, wear, fuel, compound, order[lap], road
                )
                compound = order[lap]
                estimate, variance = 0.98, 0.06**2
                slip = pressure = 0.0
                applied = 1.0
                x, y, yaw, v, steer, s = z[:6]
            if i % 10 == 0 or s == MERGE:
                frames[n] = np.array(
                    [clock, s, x, y, yaw, v, steer, applied, temp, wear, fuel, compound, 0]
                )
                n += 1
            plant[0] = controller[0] = DRY + fuel
            plant[8] = p[8] * 1.02 * traction(compound, temp, wear)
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
            temp, wear = tread(compound, temp, wear, v, slip, ay, applied, road)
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
                    pit = lap > 0 and order[lap] >= 0
                    summary[lap] = np.array([cross, temp, wear, fuel, int(pit), float(n)])
                    frames[n] = np.array(
                        [
                            clock,
                            end,
                            nx,
                            ny,
                            heading,
                            speed,
                            delta,
                            applied,
                            temp,
                            wear,
                            fuel,
                            compound,
                            0,
                        ]
                    )
                    n += 1
                    z[5] -= length
                    if lap + 1 < laps:
                        times[lap + 1, 0] = cross
                    break
        else:
            return "timeout", frames[:n], times, summary
    return "", frames[:n], times, summary


def race(sim, model, plan, road=35.0, fuel=FUEL):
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
        route(sim),
        schedule(plan),
        fuel,
        94.0,
        0.0,
        road,
    )
