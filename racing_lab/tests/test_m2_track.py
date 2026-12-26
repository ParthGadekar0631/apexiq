import numpy as np
import pytest

from racing_lab.m2_track import Track


def test_reject_corrupt_geometry():
    for bad in [np.zeros((1159, 4)), np.full((1159, 4), np.nan), np.zeros((2, 4))]:
        with pytest.raises(ValueError):
            Track(bad)
