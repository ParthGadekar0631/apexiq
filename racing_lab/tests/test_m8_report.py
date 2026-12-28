import json

import pytest

from racing_lab.m1 import write_csv
from racing_lab.m4_design import DOC
from racing_lab.m8_design import cases
from racing_lab.m8_report import decision, read, summarize
from racing_lab.m8_score import fingerprints


def test_frozen_m8_evidence(tmp_path):
    source = DOC / "m8"
    lock = json.loads((source / "lock.json").read_bytes())
    assert lock["cases"] == cases()
    assert lock["source"] == fingerprints()
    rows = summarize(read(source))
    write_csv(tmp_path / "summary.csv", rows)
    write_csv(tmp_path / "decision.csv", [decision(rows)])
    for name in ("summary.csv", "decision.csv"):
        assert (source / name).read_bytes() == (tmp_path / name).read_bytes()
    noisy = next(r for r in rows if r["profile"] == "all" and r["mode"] == "noisy")
    noisy["invalid"] = 1
    assert not decision(rows)["passed"]


def test_duplicate_rejected(tmp_path):
    header, row, *_ = (DOC / "m8/scores.csv").read_text().splitlines()
    (tmp_path / "scores.csv").write_text(f"{header}\n{row}\n{row}")
    with pytest.raises(ValueError, match="duplicate"):
        read(tmp_path)
