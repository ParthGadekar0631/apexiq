"""T01–T04. Synthetic fixtures only. PostgreSQL test schemas roll back after each case."""

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from src.warehouse import connect, load, migrate, read_snapshot


@pytest.fixture
def db():
    schema = sql.Identifier("qa_" + uuid4().hex)
    with connect() as client, client.transaction(force_rollback=True):
        client.execute(sql.SQL("create schema {}").format(schema))
        client.execute(sql.SQL("set local search_path to {}").format(schema))
        migrate(client)
        yield client


@pytest.fixture
def race():
    start = datetime(2025, 1, 1, 10, tzinfo=UTC)

    def stamp(lap):
        return (start + timedelta(minutes=2 * lap)).isoformat()

    def entry(driver, **kwargs):
        return dict(session_key=42, driver_number=driver, **kwargs)

    # Five observations below the field median, five above. A's first stop is lane-only.
    stops = {1: [None, 3.5, 3.6], 2: [2.4] * 5, 3: [2.6] * 3}
    bounds = {1: [3, 6, 9, 12], 2: [1, 3, 5, 7, 9, 10], 3: [3, 6, 9, 12]}
    return {
        "sessions": [
            {
                "session_key": 42,
                "meeting_key": 99,
                "session_name": "Race",
                "year": 2025,
                "location": "Synthetic",
                "date_start": stamp(0),
            }
        ],
        "drivers": [
            entry(i, full_name=f"Driver {i}", team_name=team) for i, team in enumerate("ABCD", 1)
        ],
        "session_result": [
            entry(
                i,
                position=pos,
                dns=i == 4,
                dnf=i == 2,
                dsq=False,
                number_of_laps=bounds.get(i, [0])[-1],
            )
            for i, pos in enumerate([1, None, 4, None], 1)
        ],
        "pit": [
            entry(
                i,
                lap_number=lap,
                date=stamp(lap),
                lane_duration=22 if value is None else 20,
                stop_duration=value,
            )
            for i, times in stops.items()
            for lap, value in zip(bounds[i][:-1], times, strict=True)
        ],
        "laps": [
            entry(
                i,
                lap_number=lap,
                date_start=stamp(lap - 1),
                lap_duration=120,
                is_pit_out_lap=lap - 1 in ends,
            )
            for i, ends in bounds.items()
            for lap in range(1, ends[-1] + 1)
        ],
        "stints": [
            entry(
                i,
                stint_number=num,
                compound="HARD",
                tyre_age_at_start=0,
                lap_start=1 if num == 1 else ends[num - 2] + 1,
                lap_end=end,
            )
            for i, ends in bounds.items()
            for num, end in enumerate(ends, 1)
        ],
        "weather": [{"session_key": 42, "date": stamp(0), "rainfall": 0, "track_temperature": 30}],
        "race_control": [
            {
                "session_key": 42,
                "date": stamp(0),
                "category": "Flag",
                "flag": "GREEN",
                "message": "Synthetic green",
                "lap_number": 1,
            }
        ],
    }


def snapshot(root, race):
    """Materialize the same JSON, marker and successful manifest contract as the API client."""
    folder = root / "raw" / "synthetic" / "42"
    folder.mkdir(parents=True)
    (folder / "ready").touch()
    (root / "manifests").mkdir()
    with (root / "manifests" / "synthetic.jsonl").open("w") as manifest:
        for endpoint, rows in race.items():
            calendar = endpoint == "sessions"
            payload = json.dumps(rows).encode()
            ((folder.parent if calendar else folder) / f"{endpoint}.json").write_bytes(payload)
            event = {
                "endpoint": endpoint,
                "params": {} if calendar else {"session_key": 42},
                "sha256": sha256(payload).hexdigest(),
                "validation": "passed",
            }
            print(json.dumps(event), file=manifest)
    return folder


def state(db):
    tables = [
        "dim_entry",
        "fact_result",
        "fact_stop",
        "fact_stint",
        "fact_lap",
        "race_control",
        "weather",
        "v_scorecard",
    ]
    return {name: db.execute(f"select * from {name} order by 1,2").fetchall() for name in tables}


def test_t01_snapshot_replay(db, race, tmp_path):
    race["pit"].append(race["pit"][0].copy())  # byte-identical duplicate key
    folder = snapshot(tmp_path, race)
    payload, checksum = read_snapshot(folder)
    load(db, payload, 42, "synthetic", checksum)
    before = state(db)
    assert [len(before[t]) for t in ("fact_result", "fact_stop", "fact_lap", "fact_stint")] == [
        4,
        11,
        34,
        14,
    ]
    migrate(db)
    payload, checksum = read_snapshot(folder)
    assert load(db, payload, 42, "synthetic", checksum) == "unchanged"
    assert state(db) == before
    (folder / "pit.json").write_bytes(b"[]")
    with pytest.raises(ValueError, match="Checksum mismatch"):
        read_snapshot(folder)
    assert state(db) == before


def test_t02_starters_and_no_fanout(db, race):
    load(db, race, 42, "synthetic", "a")
    assert db.execute("select count(*) from v_overview").fetchone() == (4,)
    result = db.execute("""select starts,wins,podiums,dnfs,dsqs,total,podium_rate,dnf_rate
                           from v_scorecard where team_name is null""").fetchone()
    assert result[:6] == (3, 1, 1, 1, 0, 11)
    assert [float(v) for v in result[6:]] == pytest.approx([1 / 3, 1 / 3])
    assert db.execute("""select starts,podium_rate,dnf_rate,slow_rate,excess_s
                         from v_scorecard where team_name='D'""").fetchone() == (
        0,
        None,
        None,
        None,
        None,
    )


def test_t03_lane_only_and_team_selection(db, race):
    load(db, race, 42, "synthetic", "a")
    assert db.execute("""select lane,stationary,gap,flagged,excess from v_pit
                         where team_name='A' and lap_number=3""").fetchone() == (
        22,
        None,
        None,
        None,
        None,
    )
    assert db.execute("""select distinct benchmark from v_pit where team_name='A'
                         """).fetchall() == [(Decimal("2.5"),)]
    result = db.execute("""select total,usable,benchmark,median_s,p95_s,lane_s
                           from v_scorecard where team_name is null""").fetchone()
    assert result[:3] == (11, 10, Decimal("2.5"))
    assert result[3:] == pytest.approx((2.5, 3.555, 20))
    assert db.execute("""select median_s,benchmark from v_scorecard where team_name='A'
                         """).fetchone() == (3.55, Decimal("2.5"))


def test_t04_strict_threshold_and_review(db, race):
    load(db, race, 42, "synthetic", "a")
    assert (
        db.execute("""select session_key,driver_number,lap_number,stationary,benchmark,gap,
                         flagged,review_reason is not null from v_pit
                         where team_name='A' and gap is not null order by lap_number""").fetchall()
        == [
            (42, 1, 6, Decimal("3.5"), Decimal("2.5"), 1, False, False),
            (42, 1, 9, Decimal("3.6"), Decimal("2.5"), Decimal("1.1"), True, True),
        ]
    )
    assert db.execute("""select comparable,slow,slow_rate,excess_s from v_scorecard
                         where team_name is null""").fetchone() == (
        10,
        1,
        Decimal("0.1"),
        Decimal("2.4"),
    )
    db.execute("update fact_stop set exception_reason='Synthetic incident' where stop_duration=3.6")
    assert db.execute("""select slow_rate,adjusted_rate,benchmark from v_scorecard
                         where team_name is null""").fetchone() == (
        Decimal("0.1"),
        0,
        Decimal("2.5"),
    )


@pytest.mark.parametrize("problem", ["nine_stops", "two_teams", "all_missing"])
def test_unsupported_benchmark(db, race, problem):
    if problem == "nine_stops":
        race["pit"][-1].update(stop_duration=0, lane_duration=-2)
    elif problem == "two_teams":
        race["drivers"][2]["team_name"] = "B"
    else:
        for stop in race["pit"]:
            stop["stop_duration"] = None
    load(db, race, 42, "synthetic", "a")
    assert db.execute("""select distinct benchmark,comparable,slow_rate,excess_s
                         from v_scorecard""").fetchall() == [(None, 0, None, None)]
    assert db.execute("select count(*) from v_pit where flagged is not null").fetchone() == (0,)
    if problem == "nine_stops":
        assert db.execute("select count(lane),count(stationary) from v_pit").fetchone() == (10, 9)


def test_null_status_and_disqualification(db, race):
    race["session_result"][0]["dsq"] = True
    race["session_result"][1]["dns"] = None
    load(db, race, 42, "synthetic", "a")
    assert db.execute("""select sum(starts),sum(wins),sum(podiums),sum(dnfs),sum(dsqs),
                          sum(missing_status) from v_overview""").fetchone() == (2, 0, 0, 0, 1, 1)


def test_overlap_unassigned_and_transition_check(db, race):
    race["stints"][1]["lap_start"] = 3
    race["stints"][2]["lap_start"] = 8
    load(db, race, 42, "synthetic", "a")
    assert db.execute("""select lap_number,assignment,stint_number from fact_lap
                         where entry_id=42001 and lap_number in (3,4,7)
                         order by lap_number""").fetchall() == [
        (3, "overlap", None),
        (4, "matched", 2),
        (7, "unmatched", None),
    ]
    assert db.execute("""select transition,is_pit_out_lap from v_transition
                         where entry_id=42001 order by lap_number""").fetchall() == [
        (False, True),
        (False, True),
        (True, True),
    ]
    assert db.execute("select count(*) from fact_lap").fetchone() == (34,)


def test_late_failure_rolls_back_and_retry_replaces(db, race):
    load(db, race, 42, "synthetic", "a")
    before = state(db)
    race["pit"][1]["stop_duration"] = 50
    race["weather"].append(race["weather"][0].copy())
    with pytest.raises(psycopg.errors.UniqueViolation):
        load(db, race, 42, "bad", "b")
    assert state(db) == before
    assert db.execute("select run_id,digest from dim_race").fetchone() == ("synthetic", "a")
    race["weather"].pop()
    load(db, race, 42, "corrected", "c")
    assert db.execute("select count(*),max(stationary) from v_pit").fetchone() == (11, 50)
    assert state(db)["dim_entry"] == before["dim_entry"]


def test_unresolved_and_referential_integrity(db, race):
    race["laps"][0]["driver_number"] = 100
    with pytest.raises(ValueError, match="Unresolved"):
        load(db, race, 42, "bad", "b")
    with pytest.raises(psycopg.errors.ForeignKeyViolation), db.transaction():
        db.execute("insert into fact_result(entry_id) values (42001)")
    assert db.execute("select count(*) from dim_race").fetchone() == (0,)


def test_unknown_team_does_not_duplicate_field_totals(db, race):
    race["drivers"][0]["team_name"] = None
    load(db, race, 42, "synthetic", "a")
    assert db.execute("""select starts,total from v_scorecard where team_name is null
                         """).fetchall() == [(3, 11)]


def test_sessions_isolate_driver_keys_and_unknown_control_text(db, race):
    load(db, race, 42, "synthetic", "a")
    for feed in race.values():
        for record in feed:
            record["session_key"] = 10006
    race["sessions"][0]["meeting_key"] = 100
    race["race_control"][0]["message"] = None
    race["pit"][0].update(lap_number=21, stop_duration=20)
    for row in race["pit"][1:]:
        row["stop_duration"] = 3
    load(db, race, 10006, "synthetic", "b")
    assert db.execute(
        "select session_key,benchmark,total from v_scorecard where team_name is null order by 1"
    ).fetchall() == [(42, Decimal("2.5"), 11), (10006, 3, 11)]
    assert db.execute(
        "select entry_id,exception_reason from v_pit where lap_number=21"
    ).fetchall() == [(10006001, None)]
