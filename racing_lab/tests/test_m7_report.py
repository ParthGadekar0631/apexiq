import json
import os
from pathlib import Path

import numpy as np
import pytest

from racing_lab.m1 import write_csv
from racing_lab.m4_design import DOC
from racing_lab.m4_replay import Replay
from racing_lab.m7_design import cases
from racing_lab.m7_policy import evaluate
from racing_lab.m7_report import decision, read, summarize
from racing_lab.m7_score import models


def test_m7_evidence(tmp_path):
    source = DOC / "m7"
    matrix = read(source)
    report = summarize(matrix)
    write_csv(tmp_path / "summary.csv", report)
    write_csv(tmp_path / "decision.csv", [decision(matrix, report)])
    for name in ("summary.csv", "decision.csv"):
        assert (source / name).read_bytes() == (tmp_path / name).read_bytes()
    matrix["regression"]["m7"][0, 0] = np.nan
    assert not decision(matrix, report)["passed"]


@pytest.mark.skipif(not {"M6_RUN", "M7_RUN"} <= os.environ.keys(), reason="private checkpoints")
def test_m7_regression():
    folder = Path(os.environ["M7_RUN"])
    assert json.loads((folder / "selection.json").read_bytes()) == json.loads(
        (DOC / "m7/selection.json").read_bytes()
    )
    sim = Replay()
    policies = models(sim, folder, Path(os.environ["M6_RUN"]))
    for i, j in [(0, 0), (1, 3)]:
        case = cases()[1]["regression"][i]
        _, old, new = policies[j]
        assert sim.score(case, old)["reason"] == "boundary"
        result = evaluate(sim, case, new)
        assert result["valid"] and result["clearance_m"] > 0
        assert result["seconds"] < sim.score(case, sim.model(None), 0)["seconds"]
