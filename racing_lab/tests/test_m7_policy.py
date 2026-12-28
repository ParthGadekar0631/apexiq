import numpy as np
import pytest

from racing_lab.m3_env import observe
from racing_lab.m3_train import DIM, HIDDEN, OBS, features
from racing_lab.m7_policy import authority, calibrated, clearance, conditioned, inputs, penalty
from racing_lab.m7_train import reset


def test_training_and_replay_actions():
    rng = np.random.default_rng(5)
    basis = rng.normal(size=(HIDDEN, OBS + 1))
    w = rng.normal(size=(DIM, 3))
    table = np.ones((1600, 13))
    z = np.array([12.0, 0.0, 0.0, 45.0, 0.0, 930.0, 0.0, 0.0, 0.0, 1.0])
    for grip in (0.90, 0.93, 1.0, 1.06):
        b, v, _ = conditioned((basis, w, False), grip)
        np.testing.assert_allclose(
            features(observe(table, z, False), b) @ v, inputs(table, z, basis, grip) @ w
        )
    assert authority(0.9) < authority(0.93) < authority(1.0) == 1.0


def test_clearance_and_reset():
    table = np.zeros((1600, 13))
    table[:, 8] = table[:, 10] = np.arange(1600) * 0.5 + 430
    table[:, 9] = 4
    table[:, 11] = -4
    p = np.array([835.0, 3.6, 5.5, 2.0, 0, 0, 0, 0, 1.93])
    initial = np.array([450.0, 0.0, 0.0, 90.0, 0.0, 450.0, 0.0, 0.0, 0.0, 1.0])
    plant, z = p.copy(), initial.copy()
    assert clearance(table, p, z) == pytest.approx(2.8)
    reset(initial, z, plant, p, np.array([0.9, -2.0, 2.7]))
    assert penalty(clearance(table, p, z)) > penalty(0.25) == 0
    assert z[3] == 88 and plant[8] == pytest.approx(0.9 * p[8])
    reset(initial, z, plant, p, np.array([1.0, 0.0, 0.0]))
    np.testing.assert_equal(z, initial)
    np.testing.assert_equal(plant, p)


def test_grip_restored_after_error():
    from types import SimpleNamespace

    sim = SimpleNamespace(env=SimpleNamespace(p=np.ones(12)))
    with pytest.raises(RuntimeError), calibrated(sim, 0.9):
        assert sim.env.p[8] == 0.9
        raise RuntimeError
    assert sim.env.p[8] == 1
