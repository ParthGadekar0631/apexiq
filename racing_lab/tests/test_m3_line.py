import numpy as np
from scipy.optimize import check_grad

from racing_lab.m3_line import bending


def test_curvature_gradient():
    points = np.array([[0.0, 0], [1.0, 0.1], [2.0, 0.4], [3.0, 0.2]])
    assert (
        check_grad(
            lambda x: bending(x.reshape(-1, 2))[0],
            lambda x: bending(x.reshape(-1, 2))[1].ravel(),
            points.ravel(),
        )
        < 1e-5
    )
    assert bending(np.array([[0.0, 0], [1.0, 0], [3.0, 0]]))[0] == 0
