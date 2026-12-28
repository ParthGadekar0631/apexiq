import csv
import json
import os
from pathlib import Path

import numpy as np
import pytest

from racing_lab.m1 import write_csv
from racing_lab.m2_physics import Vehicle
from racing_lab.m3_env import parameters
from racing_lab.m4_design import ALL_SEEDS, DOC
from racing_lab.m11_fit import bands, traces
from racing_lab.m11_physics import forces
from racing_lab.m11_replay import estimate_grip
from racing_lab.m11_report import summarize, validation
from racing_lab.m11_score import fresh

ROOT = DOC / "m11"


def test_no_grip_innovation_when_unobservable():
    p = np.r_[parameters(Vehicle()), 0.72]
    packet = np.array([77.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    assert not estimate_grip(p, 1.0, 0.001, packet, False)[2]
    plant = p.copy()
    plant[8] *= 0.91
    packet[3] = 0.08
    packet[1:3] = forces(plant, 77.0, 0.08, 0.0)
    assert not estimate_grip(p, 1.0, 0.001, packet, True)[2]
    assert estimate_grip(p, 1.0, 0.001, packet, False)[0] < 1
    packet[5] = 1.0
    assert not estimate_grip(p, 1.0, 0.001, packet, False)[2]


@pytest.mark.parametrize("folder", [ROOT, ROOT / "initial"])
def test_archived_scores(tmp_path, folder):
    dest = tmp_path / "summary.csv"
    write_csv(dest, summarize(folder))
    assert dest.read_bytes() == (folder / dest.name).read_bytes()


def test_fresh_starts():
    setups = {r["case"]: r for r in fresh()}
    expected = {(i, m, s) for i in setups for s in ALL_SEEDS for m in ("noisy", "stress")}
    with (ROOT / "fresh.csv").open() as f:
        for row in csv.DictReader(f):
            i = int(row["case"])
            expected.remove((i, row["mode"], int(row["seed"])))
            for key, v in setups[i].items():
                assert type(v)(row[key]) == v
            assert row["valid"] == "True" and float(row["clearance_m"]) >= 0
    assert not expected


@pytest.mark.skipif(
    not {"M1_V1", "M11_JSON"} <= os.environ.keys(), reason="local race snapshots and replay"
)
def test_laps(tmp_path):
    train, test = traces(Path(os.environ["M1_V1"]))
    assert len(train) == 14 and len(test) == 19 and train.keys().isdisjoint(test)
    data = json.loads(Path(os.environ["M11_JSON"]).read_bytes())
    for name, rows in [("bands.csv", bands(test)), ("validation.csv", validation(data, test))]:
        write_csv(tmp_path / name, rows)
        assert (tmp_path / name).read_bytes() == (ROOT / name).read_bytes()
