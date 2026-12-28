import os
from pathlib import Path

import numpy as np
import pytest

from racing_lab.m8_score import Replay, policies
from racing_lab.m11_replay import simulate
from racing_lab.m11_score import sector
from racing_lab.m12_replay import rollout, warm
from racing_lab.m12_track import Lesmo
from racing_lab.m12_tyre import advance, cases, factor


def test_heat_wear_and_cooling():
    t, w = advance(94.0, 0.1, 65.0, 0.09, 28.0, -0.8, 30.0)
    assert t > 94.0 and w > 0.1
    assert advance(t, w, 65.0, 0.0, 0.0, 0.0, 30.0)[0] < t
    assert advance(t, 1.0, 65.0, 0.0, 0.0, 0.0, 30.0)[1] == 1.0
    assert factor(94.0, 0.0) > factor(70.0, 0.0) and factor(94.0, 0.0) > factor(118.0, 0.0)
    assert factor(94.0, 0.0) > factor(94.0, 0.4)


@pytest.mark.skipif(not {"M6_RUN", "M7_RUN"} <= os.environ.keys(), reason="local policies")
def test_lesmo_no_preview_and_warm_start():
    sim = Lesmo()
    assert list(sim.gates[-3:]) == [2602.0, 2872.0, 3150.0]
    parent = policies(Replay(), Path(os.environ["M7_RUN"]), Path(os.environ["M6_RUN"]))[21]
    model = warm(parent)
    case = list(cases(12002, 6))[4]
    trace, gates, log, status, inputs, rewards = rollout(sim, case, model)
    assert not status and np.all(np.diff(gates) > 0)
    old = simulate(sector(), {**case, "profile": "drop"}, parent, "noisy")[0]
    np.testing.assert_allclose(trace[1, 6:], old[1, 6:], atol=1e-9)
    same = rollout(sim, {**case, "target": case["start"]}, model)
    n = np.searchsorted(trace[:, 5], case["onset"])
    np.testing.assert_array_equal(trace[:n], same[0][:n])
    assert np.all(np.diff(log[:, 7]) >= 0)
    assert log[-1, 7] > log[0, 7]
    assert len(inputs) == len(rewards) == (len(log) + 4) // 5
