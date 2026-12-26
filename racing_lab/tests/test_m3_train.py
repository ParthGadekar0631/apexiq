import numpy as np

from racing_lab.m3_train import gae, gradient


def test_gae_does_not_cross_episodes():
    actual = gae(np.array([1.0, 2.0]), np.array([0.5, 10.0, 5.0]), np.array([1.0, 0.0]))
    np.testing.assert_allclose(actual, [0.5, 2 - 10 + 0.995 * 5])


def test_ppo_ratio_gradient():
    old = np.zeros((4, 3))
    noise = np.array([[1.0, 0.0]] * 4)
    pred = old.copy()
    pred[:, 0] = [1, -1, 0, 0]
    adv = np.array([1.0, -1.0, 1.0, -1.0])
    g = gradient(pred, old, noise, adv, np.ones(4), 1.0)
    np.testing.assert_allclose(g[:, 0], [0.0, 0.0, -1.0, 1.0])
    assert np.all(g[:, 2] == -1)
