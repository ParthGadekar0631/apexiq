from racing_lab.m6_design import Stopper, split


def test_split():
    dev, test = split()
    assert (len(dev), len(test)) == (12, 120)
    assert (dev, test) == split()


def test_stopping():
    s = Stopper()
    assert not s.update(5000, 1, -0.01)
    assert not s.update(10000, 0, 0.01)
    for step in (15000, 20000, 25000):
        assert not s.update(step, 0, 0.0096)
    assert s.update(30000, 1, -0.02)
    assert s.best == 10000
    assert Stopper().update(250000, 0, 0)
