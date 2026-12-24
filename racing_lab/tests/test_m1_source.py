import json

import pytest
import requests

from racing_lab import m1_source as source


def test_retry_and_replay(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(source, "throttle", lambda delay=0: calls.append(delay))
    statuses = iter([429, 200, 200, 200])

    def get(url, params, timeout):
        response = requests.Response()
        response.status_code = next(statuses)
        response.headers["Retry-After"] = "6"
        response._content = json.dumps([{**params, "date": "2025-09-07T13:10:00Z"}]).encode()
        return response

    monkeypatch.setattr(requests, "get", get)
    records = {k: source.fetch(tmp_path, 1, k) for k in source.FEEDS}
    assert calls == [0, 6, 0, 0, 0]
    assert len((tmp_path / "manifest.jsonl").read_text().splitlines()) == 4
    (tmp_path / "ready.json").write_text(json.dumps(records))
    assert source.load(tmp_path, 1)["intervals"][0]["driver_number"] == 1
    with pytest.raises(ValueError):
        source.load(tmp_path, 4)
    (tmp_path / "car_data-2.json").write_bytes(b"[]")
    with pytest.raises(ValueError, match="Checksum"):
        source.load(tmp_path, 1)
