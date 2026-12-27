import csv
import json
import os
from pathlib import Path

import pytest

from racing_lab.m1 import write_csv
from racing_lab.m4_design import ALL_SEEDS, DOC
from racing_lab.m6_design import Stopper
from racing_lab.m6_report import describe
from racing_lab.m6_score import selections


def test_reproduce_evidence(tmp_path):
    source = DOC / "m6"
    write_csv(tmp_path / "descriptive.csv", describe(source))
    assert (source / "descriptive.csv").read_bytes() == (tmp_path / "descriptive.csv").read_bytes()
    with (source / "development.csv").open() as f:
        history = list(csv.DictReader(f))
    chosen = json.loads((source / "selection.json").read_bytes())["selected"]
    for seed in ALL_SEEDS:
        stop = Stopper()
        group = [r for r in history if int(r["seed"]) == seed]
        for i, r in enumerate(group, 1):
            assert int(r["step"]) == 5000 * i
            done = stop.update(i * 5000, int(r["invalid"]), float(r["median_ms"]) / 1000)
            assert done == (i == len(group))
            assert int(r["best"]) == stop.best
        assert chosen[str(seed)] == stop.best


@pytest.mark.skipif("M6_RUN" not in os.environ, reason="local M6 checkpoints required")
def test_local_selection():
    folder = Path(os.environ["M6_RUN"])
    assert selections(folder) == json.loads((DOC / "m6/selection.json").read_bytes())["selected"]
