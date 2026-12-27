import os
from pathlib import Path

import numpy as np
import pytest

from racing_lab.m5_export import export, frames


def test_fractional_gate_and_pedal_alignment():
    trace = np.zeros((3, 8))
    trace[:, 0] = [0, 1, 2]
    trace[:, 7] = [0, -1, 1]
    rows = frames(trace, [0.2, 0.3], 0.015)
    assert rows[-1][:3] == [0.015, 1200, 1.5]
    assert [r[7] for r in rows] == [-1, 1, 1]
    with pytest.raises(ValueError):
        frames(trace, [0.2, 0.3], 0.03)


@pytest.mark.skipif("M4_RUN" not in os.environ, reason="local checkpoints required")
def test_locked_replay():
    weights = os.getenv("M0_WEIGHTS")
    data = export(Path(os.environ["M4_RUN"]), Path(weights) if weights else None)
    assert len({r["case"] for r in data["runs"]}) == 3
    for case in data["runs"]:
        for key in ("base", "early", "late"):
            sample = case[key]
            t, s = np.array(sample["frames"]).T[:2]
            assert (np.diff(s) > 0).all()
            np.testing.assert_allclose(np.interp(data["gates"], s, t), sample["gates"], atol=0.01)
    if weights:
        assert data["failure"]["frames"][-1][-1] == 0
    for driver in ("VER", "NOR", "PIA"):
        assert len(data["derived"][driver]["speed"]) == 76
