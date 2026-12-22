"""T05 / FR05 synthetic two-compound event. No historical timings or network."""

from datetime import UTC, datetime, timedelta

import pytest

from src.strategy import compare, prepare


@pytest.fixture
def case():
    start = datetime(2025, 1, 1, tzinfo=UTC)
    laps = [
        {
            "lap_number": i,
            "lap_duration": 90 + i if i <= 20 else 80 + (i - 20),
            "date_start": start + timedelta(seconds=100 * (i - 1)),
            "is_pit_out_lap": i == 21,
            "assignment": "matched",
            "stint_number": 1 + int(i > 20),
        }
        for i in range(1, 54)
    ]
    stints = [
        {
            "stint_number": 1,
            "lap_start": 1,
            "lap_end": 20,
            "compound": "MEDIUM",
            "tyre_age_at_start": 0,
        },
        {
            "stint_number": 2,
            "lap_start": 21,
            "lap_end": 53,
            "compound": "HARD",
            "tyre_age_at_start": 0,
        },
    ]
    weather = [{"date": start + timedelta(minutes=i), "rainfall": 0} for i in range(92)]
    control = [
        {"flag": "GREEN", "date": start, "message": "GREEN LIGHT"},
        {"flag": "CHEQUERED", "date": weather[-1]["date"], "message": "CHEQUERED FLAG"},
    ]
    return laps, stints, [{"lap_number": 20}], weather, control


def test_t05_no_shift(case):
    result, trace = compare(prepare(*case), 20)
    assert result["delta"] == result["low_s"] == result["high_s"] == 0
    assert trace["affected"] == 0


def test_t05_expected_shift(case):
    samples = prepare(*case)
    result, trace = compare(samples)
    assert [s["lap"] for s in samples if s["excluded"]] == [1, 20, 21]
    assert (result["n_a"], result["n_b"]) == (18, 32)
    assert trace["models"]["MEDIUM"]["slope"] == pytest.approx(1)
    assert result["baseline"] == sum(range(106, 111)) + sum(range(81, 86)) + 20
    assert result["alternative"] == sum(range(106, 109)) + sum(range(81, 88)) + 20
    assert result["error_s"] == 20
    assert result["delta"] == 46
    assert result["low_s"] == pytest.approx(44.6)
    assert result["high_s"] == pytest.approx(47.4)
    assert "MEDIUM age 20" in result["warning"] and "HARD age 1" in result["warning"]


@pytest.mark.parametrize("alt", [-1, 0, 16, 18.1, 21, None])
def test_t05_invalid_lap(case, alt):
    with pytest.raises(ValueError, match="supported"):
        compare(prepare(*case), alt)


def test_t05_missing(case):
    for lap in case[0][1:15]:
        lap["lap_duration"] = None
    with pytest.raises(ValueError, match="Insufficient"):
        compare(prepare(*case))
    case[0][15]["lap_duration"] = None
    with pytest.raises(ValueError, match="window"):
        prepare(*case)


def test_t05_unsafe_context(case):
    laps, _, _, weather, control = case
    control.append({"flag": None, "message": "VIRTUAL SAFETY CAR", "date": weather[5]["date"]})
    with pytest.raises(ValueError, match="control"):
        prepare(*case)
    control.pop()
    weather[5]["rainfall"] = 1
    with pytest.raises(ValueError, match="weather"):
        prepare(*case)
    weather[5]["rainfall"] = 0
    laps[20]["is_pit_out_lap"] = False
    with pytest.raises(ValueError, match="out-lap"):
        prepare(*case)
