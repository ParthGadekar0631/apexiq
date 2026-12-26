import math

import pytest
from shapely import box

from racing_lab.m2_physics import State, Vehicle, gate_step, step, swept


def test_circle_and_force_budget():
    car = Vehicle()
    radius = 40
    delta = math.atan(car.wheelbase / radius)
    state = State(0, 0, 0, 18, delta)
    for _ in range(400):
        grip, drive, drag = car.limits(state.speed)
        state, lat, ax, saturated = step(car, state, delta, drag / drive, 0.01)
        assert not saturated
        assert math.hypot(ax + drag, lat) <= grip + 1e-7
    assert math.hypot(state.x, state.y - radius) == pytest.approx(radius, abs=0.001)
    state = State(0, 0, 0, 70, 0.4)
    _, ay, ax, limited = step(car, state, 0.4, -1, 0.01)
    grip, _, drag = car.limits(70)
    assert limited and math.hypot(ax + drag, ay) == pytest.approx(grip)


def test_brake_distance_and_rate():
    car = Vehicle()
    start = State(0, 0, 0, 90)
    state = start
    for _ in range(600):
        state, *_ = step(car, state, 0, -1, 0.01)
    assert state.speed == 0
    # Exact integral of v/(a+b*v^2) under full braking.
    a = car.mu * 9.81
    b = 0.5 * car.density * (car.drag_area + car.mu * car.lift_area) / car.mass
    assert state.x == pytest.approx(math.log1p(b * 90**2 / a) / (2 * b), rel=0.005)
    assert step(car, start, 0.3, 0, 0.01)[0].steer == pytest.approx(0.01 * car.steer_rate)
    assert car.limits(90)[1] < car.limits(30)[1]
    for command in (float("nan"), 2):
        with pytest.raises(ValueError):
            step(car, start, 0, command, 0.01)


def test_swept_footprint_and_gate_integrity():
    car = Vehicle()
    a = State(0, 0, 0, 50)
    b = State(0.5, 0, 0, 50)
    area = swept(car, a, b)
    assert not box(-2, -0.9, 6, 0.9).covers(area)
    assert box(-2, -2, 6, 2).covers(area)
    with pytest.raises(ValueError):
        swept(car, a, State(5, 0, 0, 50))
    gates = (0, 10, 20, 30)
    assert gate_step(gates, 1, 9.9, 10) == 2
    for s, e in [(11, 12), (9, 8), (9, 30)]:
        with pytest.raises(ValueError):
            gate_step(gates, 1, s, e)
