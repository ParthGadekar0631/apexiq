import os
from pathlib import Path

import numpy as np
import pytest

from racing_lab.m2_physics import Vehicle
from racing_lab.m3_env import parameters
from racing_lab.m8_score import Replay, policies
from racing_lab.m10_design import cases
from racing_lab.m11_physics import forces, limits, step
from racing_lab.m11_replay import simulate
from racing_lab.m11_score import sector


@pytest.mark.skipif(not {"M6_RUN", "M7_RUN"} <= os.environ.keys(), reason="private checkpoints")
def test_no_preview_or_restarts():
    sim = sector()
    m = policies(Replay(), Path(os.environ["M7_RUN"]), Path(os.environ["M6_RUN"]))[21]
    c = cases(True)[1]
    a = simulate(sim, c, m, "noisy")
    b = simulate(sim, {**c, "target": c["start"]}, m, "noisy")
    n = np.searchsorted(a[0][:, 5], c["onset"])
    np.testing.assert_array_equal(a[0][:n], b[0][:n])
    np.testing.assert_array_equal(a[2][:n], b[2][:n])
    trace, times, _, _, reason = a
    assert not reason and len(times) == 8
    join = np.searchsorted(trace[:, 5], 1200)
    assert np.max(np.diff(trace[:, 5])) < 1.1
    assert a[2][join, 1] == a[2][join - 1, 1] != 0.98
    assert np.max(np.abs(np.diff(trace[:, 3]))) < 1.0
    assert (np.diff(trace[:, 5]) > 0).all()
    np.testing.assert_allclose(
        times, np.interp(sim.gates, trace[:, 5], np.arange(len(trace)) * 0.01), atol=0.01
    )


def test_load_and_friction_circle():
    p = np.r_[parameters(Vehicle()), 0.72]
    slow = limits(p, 0.0)[0]
    cap, _, drag = limits(p, 80.0)
    assert slow < cap < slow * (1 + 0.5 * p[7] * 80**2 * p[6] / p[0] / 9.81)
    assert limits(p, 80.0)[2] > limits(p, 40.0)[2] * 3
    for pedal in (-1.0, 0.5, 1.0):
        for slip in (0.0, 0.04, 0.12):
            ax, ay = forces(p, 80.0, slip, pedal)
            assert np.hypot(ax + drag, ay) <= cap + 1e-8
            assert forces(p, 80.0, -slip, pedal)[1] == pytest.approx(-ay)
    assert forces(p, 80.0, 0.08, -1.0)[0] > forces(p, 80.0, 0.0, -1.0)[0]


def test_pressure_and_slip_have_memory():
    p = np.r_[parameters(Vehicle()), 0.72]
    run = step(p, 0.0, 0.0, 0.0, 60.0, 0.02, 0.02, -1.0, 0.0, 0.0)
    assert 0 < run[5] < np.arctan(np.tan(0.02) * 3600 / 3.6 / 420)
    assert 0 < run[6] < 1 and run[7] == -run[6]
    released = step(p, *run[:5], 0.0, 1.0, run[5], run[6])
    assert 0 < released[6] < run[6] and released[7] < 0
