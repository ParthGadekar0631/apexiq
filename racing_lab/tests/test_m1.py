import json
import os
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
import pytest

from racing_lab.m1 import GRID, matched, profile, run
from racing_lab.m1_source import DATA, ROOT


def test_continuous_and_discrete():
    points = np.arange(400, 1251, 25)
    trace = {
        "raw_m": points,
        "sector": 1900,
        "index": 12,
        "t": points / 50,
        "samples": [
            {
                "speed": 180,
                "brake": int(m > 700) * 100,
                "throttle": 100 if m <= 700 else 0,
                "n_gear": 8 if m <= 700 else 3,
            }
            for m in points
        ],
    }
    metrics, aligned, _ = profile(trace, 1900)
    assert metrics["segment_s"] == 15
    assert metrics["brake_lo_m"] == 700 and metrics["brake_hi_m"] == 725
    assert set(aligned[:, 1]) == {0, 100}
    assert set(aligned[:, 3]) == {3, 8}
    assert aligned[GRID == 710, 2].item() == 60
    with pytest.raises(ValueError, match="Incomplete"):
        profile(trace, 1700)


def test_same_laps():
    def make(ns):
        return ([{"lap": n, "reasons": [], "traffic": "timed", "gap_s": 2} for n in ns], {}, {})

    screens = {1: make([5, 6, 7]), 4: make([6, 7, 8]), 81: make([7, 8])}
    assert matched(screens, 2) == [7]
    assert matched(screens, 3) == []


@pytest.mark.skipif("M1_V1" not in os.environ, reason="requires local Monza snapshots")
def test_replay():
    reference = json.loads((ROOT.parent / "docs/racing-lab/m1/manifest.json").read_bytes())
    folders = [
        DATA / reference["sources"][name]["car_data"]["run_id"] for name in ("VER", "NOR", "PIA")
    ]
    out = run(Path(os.environ["M1_V1"]), folders)
    actual = json.loads((out / "manifest.json").read_bytes())
    assert actual["matched"] == [10, 11, 12, 15, 16, 17, 19, 21, 25, 27, 29]
    for key, value in reference["hashes"].items():
        if key.endswith((".csv", ".svg")):
            assert actual["hashes"][key] == value
        if key.endswith(".svg"):
            ElementTree.parse(out / key)
