import numpy as np
import pytest

from racing_lab.m2_track import CACHE
from racing_lab.m3_train import DIM, HIDDEN, OBS
from racing_lab.m13_race import LOSS, Circuit, burn, race, should_stop


def test_decision_and_consumption():
    assert 0 < burn(-1.0) == burn(0.0) < burn(1.0)
    assert not should_stop(-1, 9, 20, 0.429)
    assert should_stop(-1, 9, 20, 0.43)
    assert not should_stop(-1, 16, 20, 0.7)
    assert not should_stop(20, 20, 20, 1.0)
    assert not should_stop(0, 1, 20, 1.0)
    with pytest.raises(ValueError):
        race(None, None, 2, laps=2)


@pytest.mark.skipif(not (CACHE / "Monza.csv").exists(), reason="local pinned map")
def test_multi_lap_continuity():
    sim = Circuit()
    model = np.zeros((HIDDEN, OBS + 1)), np.zeros((DIM + 4, 3))
    assert 5787 < sim.length < 5799
    np.testing.assert_allclose(sim.center(sim.gates[0]), sim.center(sim.gates[-1]), atol=1e-5)
    assert np.all(np.diff(sim.gates) > 0)
    assert race(sim, model, 0, laps=1, fuel=0.001)[0] == "fuel"
    reason, frames, gates, rows = race(sim, model, 1, laps=3)
    assert not reason and np.all(np.diff(gates, axis=1) > 0)
    assert gates[1, 0] - gates[0, -1] == pytest.approx(LOSS)
    assert gates[2, 0] == gates[1, -1]
    assert np.all(np.diff(frames[:, 10]) <= 0)
    for lap in (0, 1):
        i = int(rows[lap, 5])
        np.testing.assert_allclose(frames[i, 2:8], frames[i + 1, 2:8])
        assert frames[i + 1, 1] == pytest.approx(frames[i, 1] - sim.length)
        assert frames[i + 1, 10] == frames[i, 10]
        assert frames[i + 1, 9] == (frames[i, 9] if lap else 0.0)
        assert frames[i + 1, 8] == (frames[i, 8] if lap else 82.0)
    assert rows[2, 2] > rows[1, 2] > 0
    assert np.array_equal(rows[:, 4], [1, 0, 0])


def test_matched_evidence():
    import csv

    from racing_lab.m13_score import OUT, PLANS

    with (OUT / "results.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 60
    for seed in [21, 42, 63, 84, 105]:
        for road in (25, 35, 45):
            group = {
                r["plan"]: r for r in rows if int(r["seed"]) == seed and float(r["road_c"]) == road
            }
            assert set(group) == set(PLANS)
            for name, r in group.items():
                assert float(r["fuel_left_kg"]) > 0
                saved = float(group["Stay out"]["total_s"]) - float(r["total_s"])
                assert float(r["saved_s"]) == pytest.approx(saved, abs=0.000002)
                if name != "Stay out":
                    assert float(r["break_even_loss_s"]) == pytest.approx(
                        saved + LOSS, abs=0.000002
                    )
    with (OUT / "laps.csv").open() as f:
        laps = list(csv.DictReader(f))
    for name in PLANS:
        stint = [r for r in laps if r["plan"] == name]
        assert len(stint) == 20
        assert sum(
            float(r["driving_s"]) + float(r["loss_after_s"]) for r in stint
        ) == pytest.approx(float(stint[-1]["cross_s"]), abs=0.00002)
