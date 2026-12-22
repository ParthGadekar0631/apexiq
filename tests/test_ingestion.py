"""Offline FR01 contract and recovery tests. All inputs are synthetic."""

import json
from hashlib import sha256
from unittest.mock import Mock

import pytest
import requests

from src import ingestion as api


def reply(rows, status=200):
    response = requests.Response()
    response.status_code = status
    response._content = json.dumps(rows).encode()
    return response


DRIVER = {"session_key": 42, "driver_number": 7, "team_name": "Example", "full_name": "Test"}
PIT = {
    "session_key": 42,
    "driver_number": 7,
    "date": "2025-01-01T00:00:00Z",
    "lap_number": 11,
    "lane_duration": 22,
    "stop_duration": None,
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(api.time, "sleep", Mock())
    result = api.Client(tmp_path)
    result.http.get = Mock()
    return result


def test_retry_manifest_and_raw_bytes(client):
    successful = reply([DRIVER])
    client.http.get.side_effect = [requests.Timeout(), reply({}, 503), reply({}, 429), successful]
    assert client.fetch("drivers", 42) == [DRIVER]
    events = [json.loads(line) for line in client.manifest.read_text().splitlines()]
    assert [e["http_status"] for e in events] == [None, 503, 429, 200]
    assert [e["validation"] for e in events] == ["failed"] * 3 + ["passed"]
    assert events[-1]["record_count"] == 1
    assert events[-1]["sha256"] == sha256(successful.content).hexdigest()
    assert events[-1]["params"] == {"session_key": 42}
    assert (client.base / "42/drivers.json").read_bytes() == successful.content
    assert [c.args[0] for c in api.time.sleep.call_args_list if c.args[0] > 1] == [2, 4, 61]


@pytest.mark.parametrize("status,attempts", [(503, 4), (403, 1)])
def test_retry_bounded(client, status, attempts):
    client.http.get.return_value = reply({}, status)
    with pytest.raises(requests.HTTPError):
        client.fetch("drivers", 42)
    assert client.http.get.call_count == attempts


@pytest.mark.parametrize(
    "rows",
    [
        [],
        {},
        [{"session_key": 42}],
        [dict(DRIVER, session_key=41)],
        [dict(DRIVER, driver_number=None)],
    ],
)
def test_bad_schema_fails_closed(rows):
    with pytest.raises(ValueError):
        api.validate("drivers", rows, 42)


def test_duplicate_and_conflicting_keys():
    assert api.validate("pit", [PIT, PIT], 42) == 1
    with pytest.raises(ValueError, match="Conflicting"):
        api.validate(
            "pit", [PIT, dict(PIT, lane_duration=10, date="2024-12-31T19:00:00-05:00")], 42
        )


def test_out_of_scope():
    with pytest.raises(ValueError, match="scope"):
        api.validate(
            "sessions",
            [
                {
                    "year": 2025,
                    "meeting_key": 1,
                    "session_key": 42,
                    "location": "Fixture",
                    "date_start": "2025-01-01T00:00:00Z",
                    "session_name": "Sprint",
                }
            ],
            None,
        )


def feeds():
    for name, fields in api.FIELDS.items():
        if name != "sessions":
            yield reply(
                [
                    {
                        field: {
                            "session_key": 42,
                            "driver_number": 7,
                            "lap_number": 2,
                            "stint_number": 1,
                            "date": "2025-01-01T00:00:00Z",
                        }.get(field)
                        for field in fields.split()
                    }
                ]
            )


def test_missing_feed_preserves_previous_snapshot(client, tmp_path):
    client.http.get.side_effect = list(feeds())
    client.race(42)
    first = client.base / "42"
    previous = {f: f.read_bytes() for f in first.iterdir()}
    assert (first / "ready").exists()
    next_run = api.Client(tmp_path)
    next_run.http.get = Mock(side_effect=[reply([DRIVER]), reply([])])
    with pytest.raises(ValueError, match="Empty"):
        next_run.race(42)
    assert not (next_run.base / "42/ready").exists()
    assert previous == {f: f.read_bytes() for f in first.iterdir()}


def test_orphan_not_ready(client):
    rows = list(feeds())
    rows[2] = reply([dict(PIT, driver_number=99)])
    client.http.get.side_effect = rows
    with pytest.raises(ValueError, match="Unresolved"):
        client.race(42)
    assert json.loads(client.manifest.read_text().splitlines()[-1])["stage"] == "join"
    assert not (client.base / "42/ready").exists()


@pytest.mark.parametrize("value", ["2.0", True, float("inf"), float("nan")])
def test_duration_type(value):
    with pytest.raises(ValueError, match="invalid stop_duration"):
        api.validate("pit", [dict(PIT, stop_duration=value)], 42)


def test_schema_failure_quarantines_source(client):
    client.http.get.return_value = reply([PIT, dict(PIT, lane_duration=35)])
    with pytest.raises(ValueError, match="Conflicting"):
        client.fetch("pit", 42)
    reject = json.loads((client.quarantine / "ingestion.jsonl").read_text())
    assert reject["params"] == {"session_key": 42}
    assert reject["failure_reason"].startswith("Conflicting key")
    assert api.Path(reject["source"]).read_bytes() == client.http.get.return_value.content


def test_rate_budget_carries_over(client, tmp_path):
    client.http.get.return_value = reply([DRIVER])
    client.fetch("drivers", 42)
    other = api.Client(tmp_path)
    assert len(other.history) == 1
    other.history.extend([api.time.monotonic()] * 27)
    other.pace()
    assert 60 < api.time.sleep.call_args.args[0] <= 61


def test_retry_after():
    assert api.retry_after("120") == 120
    assert api.retry_after("invalid") == 61
    assert api.retry_after("Tue, 15 Nov 1994 12:45:26 GMT") == 61


def test_resume_checksums_and_reuses_only_successful_payloads(client, tmp_path):
    replies = list(feeds())
    client.http.get.side_effect = [replies[0], reply({}, 403)]
    with pytest.raises(requests.HTTPError):
        client.race(42)
    saved = client.base / "42/drivers.json"
    assert saved.read_bytes() == replies[0].content
    resumed = api.Client(root=tmp_path, resume=client.run_id)
    resumed.http.get = Mock(side_effect=replies[1:])
    resumed.race(42)
    assert resumed.http.get.call_count == len(replies) - 1
    assert resumed.http.get.call_args_list[0].args[0].endswith("/session_result")
    assert (saved.parent / "ready").exists()
    prior = resumed.manifest.read_bytes()
    verified = api.Client(root=tmp_path, resume=resumed.run_id)
    verified.http.get = Mock(side_effect=AssertionError("Unexpected HTTP call"))
    verified.race(42)
    assert verified.manifest.read_bytes() == prior
    saved.write_bytes(saved.read_bytes() + b" ")
    with pytest.raises(ValueError, match="checksum mismatch"):
        verified.race(42)
    verified.http.get.assert_not_called()
