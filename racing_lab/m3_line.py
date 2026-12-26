"""Independent geometric planner for the frozen M2 vehicle."""

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.optimize import minimize
from shapely import contains_xy

from .m2_physics import Vehicle
from .synthetic import RaceCar, wrap


def bending(points):
    # Sum squared changes of unit tangents, with its analytic point gradient.
    delta = np.diff(points, axis=0)
    length = np.linalg.norm(delta, axis=1)[:, None]
    unit = delta / length
    turns = np.diff(unit, axis=0)
    adj = np.zeros_like(unit)
    adj[1:] += 2 * turns
    adj[:-1] -= 2 * turns
    adj = (adj - unit * (unit * adj).sum(axis=1)[:, None]) / length
    grad = np.zeros_like(points)
    grad[1:] += adj
    grad[:-1] -= adj
    return float((turns**2).sum()), grad


def optimize(track, width=1.55):
    # Offset knots every 3 m. Pin the approach and exit to avoid endpoint drift.
    s = np.arange(840.0, 1051.0, 3.0)
    base = track.center(s)
    tangent = track.center(s, 1)
    normal = (
        np.column_stack([-tangent[:, 1], tangent[:, 0]]) / np.linalg.norm(tangent, axis=1)[:, None]
    )

    def objective(offset):
        loss, grad = bending(base + offset[:, None] * normal)
        return loss + 0.00003 * offset @ offset, (grad * normal).sum(axis=1) + 0.00006 * offset

    result = minimize(
        objective,
        np.zeros(len(s)),
        method="L-BFGS-B",
        jac=True,
        bounds=[(-width, width) if 865 < x < 1030 else (0.0, 0.0) for x in s],
        options={"maxiter": 1500, "ftol": 1e-11},
    )
    if not result.success:
        raise RuntimeError(result.message)
    shift = CubicSpline(s, result.x[:, None] * normal, extrapolate=False)
    return track.center(track.stations) + np.nan_to_num(shift(track.stations))


def plan(track, optimized=True, car=None):
    car = car or Vehicle()
    s = track.stations
    xy = optimize(track) if optimized else track.center(s)
    distance = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    heading = np.unwrap(np.arctan2(*np.gradient(xy, axis=0).T[::-1]))
    curvature = np.gradient(gaussian_filter1d(heading, 12), distance)
    k = maximum_filter1d(abs(curvature), 13, origin=-6)
    aero = car.lift_area * car.density / (2 * car.mass)
    v = np.sqrt(0.88 * car.mu * 9.81 / np.maximum(k - 0.88 * car.mu * aero, 0.001))
    v = np.minimum(v, 96.0)
    for i in range(len(s) - 2, -1, -1):
        grip, _, drag = car.limits(v[i + 1])
        brake = np.sqrt(max(0.0, (0.94 * grip) ** 2 - (v[i + 1] ** 2 * k[i + 1]) ** 2)) + drag
        v[i] = min(v[i], np.sqrt(v[i + 1] ** 2 + 2 * brake * (distance[i + 1] - distance[i])))
    for i in range(1, len(s)):
        grip, drive, drag = car.limits(v[i - 1])
        available = np.sqrt(max(0.0, grip**2 - (v[i - 1] ** 2 * k[i - 1]) ** 2))
        acc = min(available, drive) - drag
        v[i] = min(v[i], np.sqrt(v[i - 1] ** 2 + 2 * acc * (distance[i] - distance[i - 1])))
    return np.column_stack([xy, v, curvature])


def diagnostic(model, track, state, s):
    angles = state.yaw + RaceCar.ray_angles
    points = (
        np.array([state.x, state.y])
        + np.stack([np.cos(angles), np.sin(angles)], axis=1)[:, None, :]
        * RaceCar.distances[None, :, None]
    )
    exits = ~contains_xy(track.allowed, points[:, :, 0], points[:, :, 1])
    rays = np.where(exits.any(axis=1), RaceCar.distances[exits.argmax(axis=1)], RaceCar.ray_length)
    t = track.center(s, 1)
    normal = np.array([t[1], -t[0]]) / np.linalg.norm(t)
    offset = ([state.x, state.y] - track.center(s)) @ normal
    width = np.interp(s, track.stations, track.widths) / 2
    error = wrap(state.yaw - np.arctan2(t[1], t[0]))
    return model(np.r_[rays / RaceCar.ray_length, offset / width, error / np.pi])
