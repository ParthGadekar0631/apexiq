import os
from pathlib import Path

import numpy as np
import pytest

from racing_lab.m2_track import CACHE
from racing_lab.m3_env import Chicane, observe
from racing_lab.m3_evaluate import Controller, trial


@pytest.mark.skipif(not (CACHE / "Monza.csv").exists(), reason="requires track")
def test_baseline_replay_and_reference():
    env = Chicane()
    z = env.initial.copy()
    z[5] = 920.0
    without = observe(env.table, z, False)
    with_ref = observe(env.table, z, True)
    assert list(np.flatnonzero(with_ref != without)) == [10]
    env.table[:, 12] = np.nan
    np.testing.assert_array_equal(observe(env.table, z, False), without)
    result, _ = trial(env, Controller(env))
    assert result["valid"] and result["seconds"] == pytest.approx(13.924, abs=0.002)


@pytest.mark.skipif("M3_RUN" not in os.environ, reason="local trained checkpoints required")
def test_frozen_agent_and_exact_replay():
    env = Chicane()
    path = Path(os.environ["M3_RUN"]) / "0-21/250000.npz"
    controller = Controller(env, path)
    assert np.linalg.norm(controller.model[1][:, :2]) > 0
    result, rows = trial(env, controller)
    assert result["valid"]
    assert result["clearance_m"] > 0
    assert result["turn1_s"] < result["turn2_s"] < result["seconds"]
    assert all(r["valid"] for r in rows)


@pytest.mark.skipif(not (CACHE / "Monza.csv").exists(), reason="requires track")
def test_gate_projection_agrees_with_crossing_plane():
    from racing_lab.m2_track import Track, source

    track = Track(source())
    xy = np.array([928.7157627425565, 1.5108253978802038])
    assert (xy - track.center(930)) @ track.center(930, 1) > 0
    assert track.project(xy, 929.8) > 930
