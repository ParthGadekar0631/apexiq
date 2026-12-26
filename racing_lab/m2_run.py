"""Repeatable flying-start physics check, with a telemetry-limited reference controller."""

from math import atan, atan2, cos, sin

import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d

from .m1 import GRID
from .m2_physics import CONTROL, State, gate_step, step, swept
from .m2_track import ENTRY, EXIT


class Reference:
    def __init__(self, track, car, band):
        self.track = track
        self.car = car
        s = track.stations
        xy = track.center(s)
        heading = np.unwrap(np.arctan2(*np.gradient(xy, axis=0).T[::-1]))
        k = abs(np.gradient(gaussian_filter1d(heading, 12), s))
        # Anticipate curvature 6 m ahead before committing grip to steering.
        k = maximum_filter1d(k, 13, origin=-6)
        v = np.interp(s, GRID, band[1]) / 3.6
        v = np.minimum(
            v,
            np.sqrt(
                0.88
                * car.mu
                * 9.81
                / np.maximum(
                    k - 0.88 * car.mu * car.lift_area * car.density / (2 * car.mass), 0.001
                )
            ),
        )
        for i in range(len(s) - 2, -1, -1):
            grip, _, drag = car.limits(v[i + 1])
            capacity = max(0.0, (0.94 * grip) ** 2 - (v[i + 1] ** 2 * k[i + 1]) ** 2) ** 0.5 + drag
            v[i] = min(v[i], np.sqrt(v[i + 1] ** 2 + 2 * capacity * (s[i + 1] - s[i])))
        self.speed = v

    def __call__(self, state, s):
        v = state.speed
        dx, dy = self.track.center(s + max(11.0, v * 0.20)) - [state.x, state.y]
        lateral = dy * cos(state.yaw) - dx * sin(state.yaw)
        steer = atan(2 * self.car.wheelbase * lateral / (dx * dx + dy * dy))
        grip, drive, drag = self.car.limits(v)
        target = np.interp(s + v * 0.10, self.track.stations, self.speed)
        force = (target - v) / 0.10 + drag
        pedal = force / (drive if force > 0 else grip)
        return float(np.clip(steer, -self.car.steer_limit, self.car.steer_limit)), float(
            np.clip(pedal, -1, 1)
        )


def simulate(track, car, policy, entry_speed, dt=0.01):
    if dt not in (0.01, 0.005):
        raise ValueError("Use 10 or 5 ms integration")
    s = ENTRY
    state = State(*track.center(s), atan2(*track.center(s, 1)[::-1]), entry_speed)
    gate = 1
    samples = []
    crossings = [0.0]
    boundary = track.allowed.boundary
    for i in range(round(30 / dt)):
        if i % round(CONTROL / dt) == 0:
            steer, pedal = policy(state, s)
        new, ay, ax, limited = step(car, state, steer, pedal, dt)
        area = swept(car, state, new)
        if not track.allowed.covers(area):
            raise ValueError(f"Boundary violation at {s:.2f} m")
        end = track.project(np.array([new.x, new.y]), s)
        index = gate_step(track.gates, gate, s, end)
        clearance = boundary.distance(area)
        samples.append(
            {
                "t_s": i * dt,
                "s_m": s,
                "x_m": state.x,
                "y_m": state.y,
                "yaw_rad": state.yaw,
                "speed_mps": state.speed,
                "steer_rad": state.steer,
                "command_rad": steer,
                "pedal": pedal,
                "lateral_mps2": ay,
                "longitudinal_mps2": ax,
                "clearance_m": clearance,
                "saturated": limited,
                "valid": True,
            }
        )
        if index != gate:
            # Intersect the physical gate normal to the local tangent.
            station = track.gates[gate]
            point = track.center(station)
            tangent = track.center(station, 1)
            before = (np.array([state.x, state.y]) - point) @ tangent
            after = (np.array([new.x, new.y]) - point) @ tangent
            if before > 1e-6 or after < -1e-6 or after <= before:
                raise ValueError("Gate must be crossed forward")
            fraction = float(np.clip(-before / (after - before), 0, 1))
            crossings.append((i + fraction) * dt)
            if index == len(track.gates):
                final = {**samples[-1], "s_m": EXIT, "t_s": crossings[-1]}
                for name, field in [
                    ("x_m", "x"),
                    ("y_m", "y"),
                    ("yaw_rad", "yaw"),
                    ("speed_mps", "speed"),
                    ("steer_rad", "steer"),
                ]:
                    final[name] += fraction * (getattr(new, field) - final[name])
                return [*samples, final], crossings
        gate, s, state = index, end, new
    raise ValueError("Timeout")
