"""Planar rear-axle bicycle in SI units. Positive steering turns left."""

from dataclasses import dataclass
from math import cos, hypot, isfinite, sin, tan

from shapely import MultiPoint

CONTROL = 0.05


@dataclass(frozen=True)
class Vehicle:
    mass: float = 835.0
    wheelbase: float = 3.6
    length: float = 5.5
    width: float = 2.0
    power: float = 640000.0
    drag_area: float = 1.05
    lift_area: float = 2.85
    density: float = 1.18
    mu: float = 1.93
    steer_limit: float = 0.48
    steer_rate: float = 1.45
    drive_fraction: float = 0.68

    def limits(self, v):
        q = 0.5 * self.density * v * v / self.mass
        grip = self.mu * (9.81 + self.lift_area * q)
        drive = min(self.power / (self.mass * max(v, 1)), self.drive_fraction * grip)
        return grip, drive, self.drag_area * q


@dataclass(frozen=True)
class State:
    x: float
    y: float
    yaw: float
    speed: float
    steer: float = 0.0

    def corners(self, car):
        c, s = cos(self.yaw), sin(self.yaw)
        return [
            (self.x + c * u - s * w, self.y + s * u + c * w)
            for u in ((car.wheelbase - car.length) / 2, (car.wheelbase + car.length) / 2)
            for w in (-car.width / 2, car.width / 2)
        ]


def step(car, state, steer, pedal, dt):
    if (
        not all(
            map(isfinite, (state.x, state.y, state.yaw, state.speed, state.steer, steer, pedal, dt))
        )
        or not 0 < dt <= 0.01
        or not -1 <= pedal <= 1
        or abs(steer) > car.steer_limit
        or state.speed < 0
    ):
        raise ValueError("Invalid state or command")
    change = car.steer_rate * dt
    delta = state.steer + max(-change, min(change, steer - state.steer))
    v = state.speed
    grip, drive, drag = car.limits(v)
    # Reserve lateral force before allocating the remaining friction circle.
    requested = tan((state.steer + delta) * 0.5) / car.wheelbase
    cap = grip / max(v * v, 1e-9)
    curvature = max(-cap, min(cap, requested))
    lateral = v * v * curvature
    available = max(0.0, grip**2 - lateral**2) ** 0.5
    wheel = pedal * (available if pedal < 0 else min(drive, available))
    speed = max(0.0, v + (wheel - drag) * dt)
    ds = (v + speed) * 0.5 * dt
    angle = ds * curvature
    mid = state.yaw + angle / 2
    new = State(state.x + ds * cos(mid), state.y + ds * sin(mid), state.yaw + angle, speed, delta)
    return new, lateral, (speed - v) / dt, abs(requested) > cap


def swept(car, start, end):
    # Enclose intermediate rotation and center arc with a conservative sagitta bound.
    turn = abs(end.yaw - start.yaw)
    travel = hypot(end.x - start.x, end.y - start.y)
    if travel > 1.2 or turn > 0.1:
        raise ValueError("Unphysical displacement")
    radius = hypot((car.length + car.wheelbase) / 2, car.width / 2)
    margin = radius * (turn**2 / 8) + travel * turn / 6 + 1e-6
    return MultiPoint(start.corners(car) + end.corners(car)).convex_hull.buffer(margin, quad_segs=4)


def gate_step(gates, index, s, next_s):
    if not 0 <= next_s - s <= 2 or not gates[index - 1] <= s < gates[index]:
        raise ValueError("Reverse motion or missed gate")
    if next_s >= gates[index]:
        if index + 1 < len(gates) and next_s >= gates[index + 1]:
            raise ValueError("Skipped gate")
        return index + 1
    return index
