import numpy as np
import pytest
from gymnasium.utils.env_checker import check_env

from racing_lab.m2_physics import State, Vehicle, step
from racing_lab.m2_track import CACHE
from racing_lab.m3_env import Chicane, integrate, parameters


def test_m2_dynamics():
    car = Vehicle()
    p = parameters(car)
    rng = np.random.default_rng(13)
    for _ in range(200):
        z = [0.2, 0.1, rng.uniform(-2, 2), rng.uniform(0, 100), rng.uniform(-0.48, 0.48)]
        cmd, pedal = rng.uniform(-0.48, 0.48), rng.uniform(-1, 1)
        expected = step(car, State(*z), cmd, pedal, 0.01)[0]
        np.testing.assert_allclose(
            integrate(p, *z, cmd, pedal), list(vars(expected).values()), atol=1e-10, rtol=0
        )


@pytest.mark.skipif(not (CACHE / "Monza.csv").exists(), reason="requires cached track")
def test_gym():
    env = Chicane()
    check_env(env, skip_render_check=True)
    env.reset()
    with pytest.raises(ValueError):
        env.step([np.nan, 1])
    while not env.done:
        obs, _, terminated, truncated, info = env.step([0, 0])
        assert obs[10] == 0 and env.observation_space.contains(obs)
    assert terminated and not truncated and info["valid"] and info["gate"] == 4
    assert info["time_s"] == pytest.approx(13.924, abs=0.003)
    with pytest.raises(RuntimeError):
        env.step([0, 0])
    env.reset()
    while not env.done:
        _, _, _, _, info = env.step([1, 1])
    assert not info["valid"]
