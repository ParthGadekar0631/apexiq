import json
import os
from pathlib import Path

import numpy as np
import pytest

from racing_lab.m1 import write_csv
from racing_lab.m2_physics import Vehicle
from racing_lab.m3_env import limits, parameters
from racing_lab.m4_design import DOC
from racing_lab.m8_estimate import update
from racing_lab.m10_design import disturbances
from racing_lab.m10_replay import filtered
from racing_lab.m10_telemetry import compare


def test_noise_stream_is_paired():
    a, delay = disturbances(106, "m8")
    b, other = disturbances(106, "noisy")
    assert delay == other == 2
    assert a.shape == (6000, 5)
    np.testing.assert_array_equal(a, b)


def test_guard_weak_brakes_and_keep_dropout_uncertainty():
    p = parameters(Vehicle())
    capacity, _, drag = limits(p, 70.0)
    v = 0.01**2
    packet = np.array([70.0, -0.2 * capacity - drag, 0.0, 0.0, -0.2, 0.0])
    assert update(p, 0.95, v, packet)[2]
    est, var, active = filtered(p, 0.95, v, packet)
    assert not active and est == 0.95 and var > v
    packet[1], packet[4], packet[5] = -capacity - drag, -1.0, 1.0
    assert filtered(p, est, var, packet)[0] == est
    packet[5] = 0
    corrected, _, active = filtered(p, est, var, packet)
    assert active and est < corrected <= 1.0


@pytest.mark.skipif("M10_JSON" not in os.environ, reason="local viewer export")
def test_replay_against_race(tmp_path):
    data = json.loads(Path(os.environ["M10_JSON"]).read_bytes())
    rows = list(compare(data))
    assert len(rows) == 54
    path = tmp_path / "telemetry.csv"
    write_csv(path, rows)
    assert path.read_bytes() == (DOC / "m10" / path.name).read_bytes()
