import os
from pathlib import Path

import numpy as np
import pytest

from racing_lab.m1 import write_csv
from racing_lab.m4_design import DOC
from racing_lab.m12_bands import bands, traces
from racing_lab.m12_report import read, summary
from racing_lab.m12_score import models
from racing_lab.m12_tyre import cases

SOURCE = DOC / "m12"


def test_disjoint_cases():
    train, dev, test = (
        {c["noise_seed"] for c in cases(k, n)} for k, n in [(12001, 144), (12002, 12), (12003, 60)]
    )
    assert len(train | dev | test) == 216


def test_pairing(tmp_path):
    rows = summary(read(SOURCE))
    write_csv(tmp_path / "summary.csv", rows)
    assert (tmp_path / "summary.csv").read_bytes() == (SOURCE / "summary.csv").read_bytes()
    assert rows[0]["pairs"] == 300
    path = tmp_path / "scores.csv"
    lines = (SOURCE / "scores.csv").read_bytes().splitlines()
    path.write_bytes(b"\n".join(lines[:-1]))
    with pytest.raises(ValueError, match="Incomplete"):
        read(tmp_path)


@pytest.mark.skipif("M1_V1" not in os.environ, reason="local snapshots")
def test_telemetry(tmp_path):
    train, test = traces(Path(os.environ["M1_V1"]))
    assert len(train) == 14 and len(test) == 19
    assert train.keys().isdisjoint(test)
    write_csv(tmp_path / "bands.csv", bands(test))
    assert (tmp_path / "bands.csv").read_bytes() == (SOURCE / "bands.csv").read_bytes()


@pytest.mark.skipif(
    not {"M12_RUN", "M7_RUN", "M6_RUN"} <= os.environ.keys(), reason="local checkpoints"
)
def test_changed_actors():
    group = models(*[Path(os.environ[k]) for k in ("M12_RUN", "M7_RUN", "M6_RUN")])
    assert len(group) == 5
    for pair in group.values():
        assert np.all(pair["M11"][1][-4:] == 0)
        assert np.any(pair["M12"][1][-4:, :2] != 0)
