import os
from pathlib import Path

import numpy as np
import pytest

from racing_lab.m2_physics import Vehicle
from racing_lab.m3_env import limits, parameters
from racing_lab.m7_policy import evaluate
from racing_lab.m8_design import cases
from racing_lab.m8_estimate import conservative, update
from racing_lab.m8_replay import result, simulate
from racing_lab.m8_score import Replay, policies


def test_brake_observation_and_dropout():
    p = parameters(Vehicle())
    cap, _, drag = limits(p, 30.0)
    packet = np.array([30.0, -0.91 * cap - drag, 0.0, 0.0, -1.0, 0.0])
    est, var, used = update(p, 1.0, 0.0036, packet)
    assert used and 0.91 < est < 0.95
    packet[-1] = 1
    next_est, next_var, used = update(p, est, var, packet)
    assert not used and next_est == est and next_var > var
    assert 0.9 <= conservative(est, var) <= est
    assert not update(p, est, var, np.zeros(6))[2]


@pytest.mark.skipif(not {"M6_RUN", "M7_RUN"} <= os.environ.keys(), reason="private models")
def test_constant_parity_and_causality():
    sim = Replay()
    model = policies(sim, Path(os.environ["M7_RUN"]), Path(os.environ["M6_RUN"]))[21]
    constant, drop = cases(True)[:2]
    expected = evaluate(sim, {**constant, "grip_scale": constant["start"]}, model)
    for mode in ("entry", "live"):
        actual = result(simulate(sim, constant, model, mode))
        for key in ("seconds", "clearance_m"):
            assert actual[key] == pytest.approx(expected[key], abs=1e-8)
    a = simulate(sim, drop, model, "noisy")
    b = simulate(sim, {**drop, "target": drop["start"]}, model, "noisy")
    n = np.searchsorted(a[0][:, 5], drop["onset"])
    np.testing.assert_array_equal(a[0][:n], b[0][:n])
    np.testing.assert_array_equal(a[2][:n], b[2][:n])
    assert not np.array_equal(a[0], b[0])
    assert np.all(a[2][:2, 4:] == 0)
    assert a[2][0, 1] == 0.98
