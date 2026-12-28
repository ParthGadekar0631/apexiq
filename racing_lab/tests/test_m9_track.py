import numpy as np
import pytest

from racing_lab.m2_track import CACHE
from racing_lab.m3_env import at
from racing_lab.m9_design import cases
from racing_lab.m9_track import GATES, Sector


def test_starts():
    dev, test = cases(True), cases()
    assert len(test) == 60 and len({c["noise_seed"] for c in dev + test}) == 68
    assert all(
        sum(c["group"] == g for c in test) == 12
        for g in ("constant", "curva", "drop", "patch", "drying")
    )


@pytest.mark.skipif(not (CACHE / "Monza.csv").exists(), reason="local geometry")
def test_physical_stations():
    sim = Sector()
    for gate in GATES:
        np.testing.assert_allclose([at(sim.table, gate, i) for i in (4, 5)], sim.track.center(gate))
    assert at(sim.table, 1500, 3) < 0 < at(sim.table, 2147.5, 3)
    assert at(sim.table, 2192, 3) < 0
    assert sim.track.stations[-1] > GATES[-1] + 140
