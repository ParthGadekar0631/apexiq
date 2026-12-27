import numpy as np

from racing_lab.m6_score import summary


def test_paired_sign_and_missing():
    times = {k: np.ones((5, 3)) for k in ("selected", "old25", "old250", "new25", "optimized")}
    times["selected"] -= 0.125
    result = summary(times)[0]
    assert result["median_ms"] == result["upper_ms"] == -125
    assert result["wins"] == 15
    times["selected"][1, 1] = np.nan
    result = summary(times)[0]
    assert result["pairs"] == 14
    assert result["upper_ms"] is None
