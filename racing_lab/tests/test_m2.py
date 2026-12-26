import csv
import json
import os
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
import pytest

from racing_lab.m2 import run
from racing_lab.m2_physics import Vehicle
from racing_lab.m2_run import simulate
from racing_lab.m2_track import CACHE, Track, source


@pytest.mark.skipif(not (CACHE / "Monza.csv").exists(), reason="local TUM geometry required")
def test_track_and_shortcut():
    data = source()
    track = Track(data)
    assert track.gates == (450, 930, 974.5, 1200)
    assert track.length == pytest.approx(5790.2, abs=0.1)
    with pytest.raises(ValueError, match="Boundary"):
        simulate(track, Vehicle(), lambda state, s: (0, 0), 92)
    with pytest.raises(ValueError, match="projection"):
        track.project(track.center(480), 450)
    with pytest.raises(ValueError):
        Track(data[::-1])
    data[180, 2] = -1
    with pytest.raises(ValueError):
        Track(data)


@pytest.mark.skipif("M2_V1" not in os.environ, reason="requires archived M1 inputs and local track")
def test_chicane():
    folder = run(Path(os.environ["M2_V1"]))
    report = json.loads((folder / "report.json").read_bytes())
    for name in ("speed.svg", "chicane.svg"):
        ElementTree.parse(folder / name)
    assert report["change_pct"] < 0.5
    assert all(np.diff(report["gate_times_s"]) > 0)
    assert report["min_clearance_m"] > 0
    assert report["saturated_steps"] == 0
    assert report["gate_times_s"][-1] == pytest.approx(15.115, abs=0.01)
    with (folder / "trajectory.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert float(rows[-1]["s_m"]) == 1200
    assert all(np.diff([float(r["s_m"]) for r in rows]) > 0)
    assert all(
        (r["pedal"], r["command_rad"])
        == (rows[i // 5 * 5]["pedal"], rows[i // 5 * 5]["command_rad"])
        for i, r in enumerate(rows[:-1])
    )
    with (folder / "validation.csv").open() as f:
        assert {r["driver"]: int(r["n"]) for r in csv.DictReader(f)} == {
            "PIA": 11,
            "VER": 4,
            "NOR": 4,
        }
