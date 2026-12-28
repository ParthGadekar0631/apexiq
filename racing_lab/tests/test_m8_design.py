import numpy as np

from racing_lab.m8_design import PROFILES, cases, disturbances, surface


def test_split_and_profiles():
    rows = cases()
    assert len(rows) == 120
    assert len({c["noise_seed"] for c in rows + cases(True)}) == 132
    for c in rows:
        kind = PROFILES.index(c["profile"])
        args = kind, c["start"], c["target"], c["onset"]
        assert surface(450, *args) == c["start"]
        assert np.isclose(surface(1200, *args), c["start"] if kind == 2 else c["target"])
        assert all(0.90 <= surface(s, *args) <= 1.06 for s in range(450, 1201))
    assert not disturbances(1, "clean")[0].any()
    assert disturbances(1, "stress")[0][:, 4].sum() > disturbances(1, "noisy")[0][:, 4].sum()
