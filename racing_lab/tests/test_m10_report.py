import os
from pathlib import Path

import pytest

from racing_lab.m1 import write_csv
from racing_lab.m4_design import DOC
from racing_lab.m9_bands import bands
from racing_lab.m10_report import decision, read, summarize
from racing_lab.m10_telemetry import GRID

SOURCE = DOC / "m10"


def test_archived_transfer(tmp_path):
    rows = summarize(read(SOURCE))
    for name, data in [("summary.csv", rows), ("decision.csv", [decision(rows)])]:
        write_csv(tmp_path / name, data)
        assert (tmp_path / name).read_bytes() == (SOURCE / name).read_bytes()


@pytest.mark.skipif("M1_V1" not in os.environ, reason="local race snapshots")
def test_archived_bands(tmp_path):
    path = tmp_path / "bands.csv"
    write_csv(path, bands(Path(os.environ["M1_V1"]), GRID))
    assert path.read_bytes() == (SOURCE / path.name).read_bytes()
