import pytest

from racing_lab.m6_train import reward


def test_reward():
    assert reward(0.05, 0.05, 0, 0, 1) == 0
    assert reward(0.06, 0.05, 0, 0, 0) == pytest.approx(1)
    assert reward(0.05, 0.05, 0, 1, 0) < reward(0.05, 0.05, 1, 0, 0) < 0
    for status in (-1, -2):
        assert reward(0.05, 0.05, 0, 0, status) == -1000
