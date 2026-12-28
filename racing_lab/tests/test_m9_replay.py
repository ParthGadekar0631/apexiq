import os
from pathlib import Path

import numpy as np
import pytest

from racing_lab.m8_score import Replay, policies
from racing_lab.m9_design import cases
from racing_lab.m9_replay import simulate
from racing_lab.m9_track import Sector


@pytest.mark.skipif(not {"M6_RUN", "M7_RUN"} <= os.environ.keys(), reason="private checkpoints")
def test_no_preview_or_restarts():
    sim = Sector()
    m = policies(Replay(), Path(os.environ["M7_RUN"]), Path(os.environ["M6_RUN"]))[21]
    c = cases(True)[3]
    a = simulate(sim, c, m, "noisy")
    b = simulate(sim, {**c, "target": c["start"]}, m, "noisy")
    n = np.searchsorted(a[0][:, 5], c["onset"])
    np.testing.assert_array_equal(a[0][:n], b[0][:n])
    np.testing.assert_array_equal(a[2][:n], b[2][:n])
    trace, times, _, _, reason = a
    assert not reason and len(times) == 5
    assert (np.diff(trace[:, 5]) > 0).all()
    np.testing.assert_allclose(
        times, np.interp(sim.gates, trace[:, 5], np.arange(len(trace)) * 0.01), atol=0.01
    )
