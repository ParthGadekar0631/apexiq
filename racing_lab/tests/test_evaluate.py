import numpy as np

from racing_lab.evaluate import episode, heading
from racing_lab.synthetic import RaceCar, RaceTrack


def test_heading_direction():
    assert [heading(np.full(7, x)) for x in (-0.1, 0, 0.1)] == [2, 1, 0]


def test_outcomes_and_repeatability():
    car = RaceCar(RaceTrack(21))
    short = episode(car, 0, heading, 1)
    assert short["timeout"] and not short["crashed"]
    crash = episode(car, 0, lambda _: 0)
    assert crash["crashed"] and not crash["timeout"]
    assert crash["first_lap_step"] is None
    assert episode(car, 0, lambda _: 0) == crash


def test_crash_after_lap_is_retained():
    car = RaceCar(RaceTrack(21))
    result = episode(car, 0, lambda state: heading(state) if not car.laps else 0)
    assert result["crashed"] and not result["timeout"]
    assert result["first_lap_step"] < result["steps"]
