import numpy as np

from racing_lab.m7_design import cases, domains


def test_domains():
    dev, groups = cases()
    assert len(dev) == 16 and len(groups["uniform"]) == 120 and len(groups["low"]) == 40
    assert [c["case"] for c in groups["regression"]] == [105, 97]
    assert all(0.90 <= r["grip_scale"] <= 0.93 for r in groups["low"])
    a = domains(21, 1000)
    np.testing.assert_array_equal(a, domains(21, 1000))
    assert a[::2, 0].max() <= 0.93
    assert np.all(np.ptp(a, axis=0) > [0.15, 5.9, 2.7])
