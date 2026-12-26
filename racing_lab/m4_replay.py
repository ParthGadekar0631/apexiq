"""Batch M2 replay. Validate swept bodies against the M2 polygon after integration."""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import shapely as geo
from numba import njit

from .m1 import write_csv
from .m3_env import Chicane, command, integrate, observe
from .m3_evaluate import Controller
from .m3_train import features
from .m4_design import STEPS, scenarios, verify


@njit(cache=True)
def point(s, knots, coef):
    i = np.searchsorted(knots, s) - 1
    u = s - knots[i]
    a, b, c, d = coef[:, i, 0]
    e, f, g, h = coef[:, i, 1]
    return (
        ((a * u + b) * u + c) * u + d,
        ((e * u + f) * u + g) * u + h,
        (3 * a * u + 2 * b) * u + c,
        (3 * e * u + 2 * f) * u + g,
    )


@njit(cache=True)
def plane(s, x, y, knots, coef):
    cx, cy, tx, ty = point(s, knots, coef)
    return (x - cx) * tx + (y - cy) * ty


@njit(cache=True)
def project(s, x, y, knots, coef, gates):
    for _ in range(3):
        cx, cy, tx, ty = point(s, knots, coef)
        s += ((x - cx) * tx + (y - cy) * ty) / (tx * tx + ty * ty)
    for gate in gates[1:]:
        if abs(s - gate) < 0.1 and (s >= gate) != (plane(gate, x, y, knots, coef) >= 0):
            lo, hi = gate - 0.5, gate + 0.5
            for _ in range(45):
                mid = (lo + hi) * 0.5
                if plane(mid, x, y, knots, coef) >= 0:
                    lo = mid
                else:
                    hi = mid
            s = (lo + hi) * 0.5
    return s


@njit(cache=True, nogil=True)
def drive(z, table, p, gates, knots, coef, basis, weights, reference, mode, scale):
    # mode bits select residual steering and pedal for nominal interventions.
    plant = p.copy()
    plant[8] *= scale
    trace = np.empty((3001, 8))
    trace[0] = z[:8]
    times = np.zeros(4)
    gate = 1
    for i in range(3000):
        if i % 5 == 0:
            a = b = 0.0
            if mode:
                obs = observe(table, z, reference)
                latent = features(obs, basis) @ weights
                if mode & 1:
                    a = np.tanh(latent[0])
                if mode & 2:
                    b = np.tanh(latent[1])
            cmd, pedal = command(table, p, z, a, b)
            z[6], z[7] = cmd, pedal
        x, y, yaw, v, steer, s = z[:6]
        nx, ny, heading, speed, delta = integrate(plant, x, y, yaw, v, steer, z[6], z[7])
        end = project(s, nx, ny, knots, coef, gates)
        z[:6] = np.array([nx, ny, heading, speed, delta, end])
        trace[i + 1] = z[:8]
        if not 0 <= end - s <= 2:
            return trace[: i + 2], times, 0.0, 1
        station = gates[gate]
        if end >= station:
            before = plane(station, x, y, knots, coef)
            after = plane(station, nx, ny, knots, coef)
            if before > 1e-6 or after < -1e-6 or after <= before:
                return trace[: i + 2], times, 0.0, 2
            fraction = min(1.0, max(0.0, -before / (after - before)))
            times[gate] = (i + fraction) * 0.01
            gate += 1
            if gate == 4:
                return trace[: i + 2], times, v + fraction * (speed - v), 0
    return trace, times, 0.0, 3


def bodies(trace, p):
    c = np.cos(trace[:, 2, None])
    s = np.sin(trace[:, 2, None])
    u = (p[1] + p[2] * np.array([-1, -1, 1, 1])) / 2
    w = p[3] * np.array([-0.5, 0.5, -0.5, 0.5])
    corners = np.stack(
        [trace[:, 0, None] + c * u - s * w, trace[:, 1, None] + s * u + c * w], axis=2
    )
    hull = geo.convex_hull(geo.multipoints(np.concatenate([corners[:-1], corners[1:]], axis=1)))
    turn = abs(np.diff(trace[:, 2]))
    travel = np.linalg.norm(np.diff(trace[:, :2], axis=0), axis=1)
    if np.any(travel > 1.2) or np.any(turn > 0.1):
        raise ValueError("Unphysical displacement")
    radius = np.hypot((p[2] + p[1]) / 2, p[3] / 2)
    return geo.buffer(hull, radius * turn**2 / 8 + travel * turn / 6 + 1e-6, quad_segs=4)


class Replay:
    def __init__(self):
        self.env = Chicane()
        self.road = self.env.track.allowed
        pts = np.asarray(self.road.exterior.coords)
        self.tree = geo.STRtree(geo.linestrings(np.stack([pts[:-1], pts[1:]], axis=1)))

    def model(self, path):
        if path is None:
            return np.zeros((1, 1)), np.zeros((1, 1)), False
        policy = Controller(self.env, path)
        return (*policy.model, policy.reference)

    def trace(self, case, model, mode=3):
        env = self.env
        z = env.initial.copy()
        z[0] -= case["lateral_m"] * np.sin(z[2])
        z[1] += case["lateral_m"] * np.cos(z[2])
        z[3] += case["speed_delta_mps"]
        spline = env.track.center
        return drive(
            z, env.table, env.p, env.gates, spline.x, spline.c, *model, mode, case["grip_scale"]
        )

    def score(self, case, model, mode=3):
        trace, times, speed, status = self.trace(case, model, mode)
        area = bodies(trace, self.env.p)
        failed = np.flatnonzero(~geo.covers(self.road, area))
        if len(failed):
            return {"valid": False, "reason": "boundary", "failure_m": trace[failed[0], 5]}
        if status:
            return {
                "valid": False,
                "reason": ("", "progress", "gate", "timeout")[status],
                "failure_m": trace[-1, 5],
            }
        _, dist = self.tree.query_nearest(area, return_distance=True, all_matches=False)
        return {
            "valid": True,
            "seconds": times[3],
            "turn1_s": times[1],
            "turn2_s": times[2],
            "exit_kmh": speed * 3.6,
            "clearance_m": dist.min(),
        }


def evaluate(folder):
    paths = verify(folder)
    replay = Replay()
    models = {"optimized": replay.model(None)}
    models.update(
        {key: replay.model(path) for key, path in paths.items() if int(key.split("-")[-1]) in STEPS}
    )

    def paired(case):
        return [
            {**case, "policy": name, **replay.score(case, model, 0 if name == "optimized" else 3)}
            for name, model in models.items()
        ]

    start = time.perf_counter()
    out = folder / "paired"
    out.mkdir(exist_ok=True)
    cases = scenarios()
    pending = [r for r in cases if not (out / f"{r['case']}.json").exists()]
    for i, rows in enumerate(map(paired, pending), 1):
        path = out / f"{rows[0]['case']}.json"
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(rows, allow_nan=False))
        temp.replace(path)
        if i % 10 == 0 or i == 1:
            print(i, len(pending), round(time.perf_counter() - start, 1), flush=True)
    scores = []
    for case in cases:
        group = json.loads((out / f"{case['case']}.json").read_bytes())
        if [r["policy"] for r in group] != list(models) or any(
            any(r[k] != v for k, v in case.items()) for r in group
        ):
            raise ValueError("Incomplete or mismatched case")
        scores.extend(group)
    write_csv(folder / "scores.csv", scores)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    evaluate(args.folder)
