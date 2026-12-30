import numpy as np
import pytest

from racing_lab.m2_track import CACHE
from racing_lab.m13_race import Circuit
from racing_lab.m14_lane import (
    BOX,
    LIMIT,
    LIMIT_IN,
    LIMIT_OUT,
    MERGE,
    SERVICE,
    route,
    traction,
    tread,
    visit,
)
from racing_lab.m14_race import PLANS, schedule


def test_compound_trade():
    assert traction(0, 94.0, 0.0) > traction(1, 94.0, 0.0) > traction(2, 94.0, 0.0)
    wear = [tread(c, 94.0, 0.55, 60.0, 0.03, 15.0, 0.5, 35.0)[1] for c in range(3)]
    assert wear[0] > wear[1] > wear[2] > 0
    for plan in PLANS.values():
        assert (schedule(plan) >= 0).sum() == len(plan)
    for plan in [
        (),
        ((1, "H"),),
        ((1, "M"), (20, "S"), (20, "H")),
        ((1, "S"), (53, "H")),
        ((1, "M"), (7, "X")),
    ]:
        with pytest.raises(ValueError):
            schedule(plan)


@pytest.mark.skipif(not (CACHE / "Monza.csv").exists(), reason="local map")
def test_lane():
    sim = Circuit()
    path = route(sim)
    z = sim.initial.copy()
    z[:2] = path[0, 1:3]
    z[2] = np.arctan2(*(path[1, 1:3] - z[:2])[::-1])
    z[3] = 50.0
    z[5] = path[0, 0]
    frames = np.zeros((1000, 13))
    n, clock, _, wear, fuel = visit(path, frames, 0, z, 0.0, 100.0, 0.53, 60.0, 1, 2, 35.0)
    f = frames[:n]
    assert np.all(np.diff(f[:, 0]) > 0)
    limited = f[(f[:, 1] >= LIMIT_IN) & (f[:, 1] <= LIMIT_OUT)]
    assert limited[:, 5].max() <= LIMIT
    arrival, release = f[f[:, 1] == BOX]
    assert arrival[5] == release[5] == 0.0
    assert release[0] - arrival[0] == pytest.approx(SERVICE)
    assert arrival[11] == 1 and release[11] == 2 and release[9] == 0
    assert np.all(np.diff(f[:, 10]) < 0) and 0 < fuel < 60 and 0 < wear < 0.1
    assert z[5] == MERGE and z[3] > LIMIT
    np.testing.assert_allclose(z[:2], sim.center(MERGE))
    assert clock > limited[-1, 0]
    assert np.max(np.abs(np.diff(f[:, 4]))) < 0.2


def test_race_ledger():
    import csv

    from racing_lab.m14_score import OUT

    def read(name):
        with (OUT / name).open() as f:
            return list(csv.DictReader(f))

    results, stops, laps = map(read, ["results.csv", "visits.csv", "laps.csv"])
    assert len(results) == 35 and len(stops) == 40 and len(laps) == 371
    for seed in (21, 42, 63, 84, 105):
        for name, plan in PLANS.items():
            (result,) = [r for r in results if r["plan"] == name and int(r["seed"]) == seed]
            assert float(result["fuel_kg"]) > 0 and float(result["peak_wear"]) < 1
            visits = [v for v in stops if v["plan"] == name and int(v["seed"]) == seed]
            assert [(int(v["lap"]), v["out"]) for v in visits] == list(plan[1:])
            for v in visits:
                assert float(v["peak_kmh"]) <= 80
                assert float(v["lane_s"]) > float(v["stationary_s"]) == SERVICE
            if seed == 42:
                rows = [l for l in laps if l["plan"] == name]
                assert [int(l["lap"]) for l in rows] == list(range(1, 54))
                assert sum(float(l["lap_s"]) for l in rows) == pytest.approx(
                    float(result["total_s"]), abs=0.00003
                )


def test_finish_pose_interpolation():
    from racing_lab.m14_score import crossings

    frames = np.zeros((3, 13))
    frames[0, :3] = [9.95, 6236.0, 446.0]
    frames[1, :3] = [10.01, 6240.8, 450.8]
    crossings(frames, [[10.0, 0.0, 0.0, 0.0, 0.0, 1]], 5790.0)
    np.testing.assert_allclose(frames[1, :3], [10.0, 6240.0, 450.0])
    np.testing.assert_allclose(frames[2, :3], [10.0, 450.0, 450.0])
