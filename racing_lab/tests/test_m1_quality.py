from datetime import UTC, datetime

import pytest

from racing_lab.m1_quality import Stream, conditions, eligible, traffic, utc


def stamp(sec):
    return datetime.fromtimestamp(sec, UTC).isoformat()


def test_half_open_utc_and_conflicts():
    rows = [{"date": stamp(x)} for x in range(5)]
    stream = Stream([*rows, rows[1]])
    assert stream.duplicates == 1
    assert stream.window(1, 3) == rows[1:3]
    assert stream.window(1, 3, True) == rows[:4]
    assert utc("1970-01-01T01:00:00+01:00") == 0
    with pytest.raises(ValueError):
        utc("1970-01-01T00:00:00")
    with pytest.raises(ValueError):
        Stream([*rows, {"date": stamp(1), "speed": 2}])


def test_leader_lapped_car_and_stale_intervals():
    intervals = Stream([{"date": stamp(100), "interval": 0, "gap_to_leader": 0}])
    ctx = {"laps": [{"driver_number": 22, "lap_number": 12, "date_start": stamp(98.5)}]}
    assert traffic(ctx, intervals, 1, 13, 100, 108) == ("leader", 1.5, None)
    assert traffic(ctx, intervals, 4, 12, 100, 108)[0] == "unknown"
    row = {"reasons": [], "gap_s": 2, "traffic": "timed"}
    assert eligible(row) and not eligible(row, 3)
    assert not eligible({**row, "traffic": "unknown"})
    assert not eligible({**row, "reasons": ["car_gap"]})


def test_conditions():
    def event(t, message, flag=None):
        return {"date": stamp(t), "message": message, "flag": flag, "sector": 2}

    ctx = {
        "stints": [
            {
                "driver_number": 4,
                "compound": "MEDIUM",
                "lap_start": 1,
                "lap_end": 30,
                "tyre_age_at_start": 0,
            }
        ],
        "pit": [],
        "weather": [{"date": stamp(t), "rainfall": 0} for t in [80, 140, 200]],
        "race_control": [event(10, "SESSION STARTED")],
    }
    assert conditions(ctx, 4, 7, 100, 185) == []
    ctx["race_control"].extend(
        [
            event(90, "YELLOW", "YELLOW"),
            event(110, "CLEAR", "CLEAR"),
            event(250, "CAR 4 (NOR) TIME DELETED - TURN 1 LAP 7"),
        ]
    )
    ctx["weather"][1]["rainfall"] = 1
    ctx["pit"].append({"driver_number": 4, "lap_number": 6})
    ctx["stints"] *= 2
    assert set(conditions(ctx, 4, 7, 100, 185)) == {
        "ambiguous_stint",
        "pit",
        "caution",
        "wet_or_unknown",
        "deleted",
    }
