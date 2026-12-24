import csv
import json
import os
from io import BytesIO
from pathlib import Path

import numpy as np
import pytest

from racing_lab.policy import SHAPES, WEIGHTS_SHA, FrozenDQN, checked_bytes
from racing_lab.synthetic import RaceCar, RaceTrack

REFERENCE = json.loads(Path(__file__).with_name("reference.json").read_text())


def weights(**changes):
    arrays = {f"arr_{i}": np.zeros(shape, np.float32) for i, shape in enumerate(SHAPES)}
    arrays.update(changes)
    data = BytesIO()
    np.savez(data, **arrays)
    return data.getvalue()


@pytest.mark.parametrize(
    "changes",
    [
        {"extra": 0},
        {"arr_0": np.zeros((48, 7), np.float32)},
        {"arr_1": np.zeros(48, np.float64)},
        {"arr_5": np.full(3, np.nan, np.float32)},
        {"arr_5": np.array([None] * 3)},
    ],
)
def test_invalid_weights(changes):
    with pytest.raises(ValueError):
        FrozenDQN(weights(**changes))


def test_greedy_and_read_only():
    model = FrozenDQN(weights(arr_5=np.array([-1, 2, 2], np.float32)))
    assert model(np.zeros(7)) == 1
    with pytest.raises(ValueError):
        model.params[-1][0] = 1
    with pytest.raises(ValueError):
        model(np.zeros(6))


def test_reset_features():
    for case in REFERENCE["cases"]:
        if not case["step"]:
            state = RaceCar(RaceTrack(21)).reset(case["start"] * np.pi / 2)
            np.testing.assert_allclose(state, case["features"], atol=1e-7, rtol=0)


def test_fingerprint(tmp_path):
    path = tmp_path / "wrong"
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="differs"):
        checked_bytes(path, WEIGHTS_SHA)


@pytest.mark.skipif("M0_WEIGHTS" not in os.environ, reason="local checkpoint required")
def test_notebook_parity():
    model = FrozenDQN(checked_bytes(Path(os.environ["M0_WEIGHTS"]), WEIGHTS_SHA))
    cases = {(c["start"], c["step"]): c for c in REFERENCE["cases"]}
    assert len(cases) == 32
    errors = []
    for start, expected in enumerate(REFERENCE["results"]):
        car = RaceCar(RaceTrack(21))
        state = car.reset(start * np.pi / 2)
        total = 0
        for step in range(650):
            if (start, step) in cases:
                case = cases[start, step]
                np.testing.assert_allclose(state, case["features"], atol=1e-7, rtol=0)
                errors.append(max(abs(model.forward(state) - np.array(case["q"]))))
                assert model(state) == case["action"]
            state, reward, done, truncated = car.step(model(state))
            total += reward
            if done or truncated:
                break
        assert (car.steps, car.laps, car.crashed) == (
            expected["steps"],
            expected["laps"],
            expected["crashed"],
        )
        assert total == pytest.approx(expected["reward"], abs=1e-6)
        assert car.progress / (2 * np.pi) == pytest.approx(expected["progress"], abs=1e-8)
    print("Max absolute Q error", max(errors))
    assert len(errors) == 32 and max(errors) <= 1e-5


@pytest.mark.skipif("M0_WEIGHTS" not in os.environ, reason="local checkpoint required")
def test_full_benchmark():
    from racing_lab.evaluate import evaluate

    path = Path(__file__).parents[2] / "docs/racing-lab/m0-episodes.csv"
    with path.open(newline="") as stream:
        expected = list(csv.DictReader(stream))
    model = FrozenDQN(checked_bytes(Path(os.environ["M0_WEIGHTS"]), WEIGHTS_SHA))
    actual = list(evaluate(model))
    assert len(actual) == len(expected) == 72
    for row, reference in zip(actual, expected, strict=True):
        for key, value in row.items():
            if key in ("progress_laps", "reward"):
                assert value == pytest.approx(float(reference[key]), abs=1e-6)
            else:
                assert ("" if value is None else str(value)) == reference[key]
