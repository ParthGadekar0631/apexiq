import numpy as np

from racing_lab.m4_summary import bootstrap, pair


def test_paired_sign_and_failures():
    result = pair(np.array([14.0, 13.0, np.nan, np.nan]), np.array([13.0, np.nan, 15.0, np.nan]))
    assert result["median_s"] == 1 and result["wins"] == 1
    assert result["penalized_s"] == -0.25
    assert [result[k] for k in ("both", "baseline_only", "policy_only", "neither")] == [1] * 4
    assert pair(np.array([np.nan]), np.array([13.0]))["median_s"] is None


def test_bootstrap_keeps_seed_pairs():
    values = np.arange(10, dtype=float)
    np.testing.assert_array_equal(bootstrap(np.stack([values, -values])), [0, 0])


def test_report_replay(tmp_path):
    import shutil
    from xml.etree import ElementTree

    from racing_lab.m4_chart import render
    from racing_lab.m4_design import DOC
    from racing_lab.m4_summary import summarize

    folder = DOC / "m4"
    summarize(folder, tmp_path)
    for name in ("seeds", "summary", "slices", "progression"):
        assert (tmp_path / f"{name}.csv").read_bytes() == (folder / f"{name}.csv").read_bytes()
    shutil.copy(folder / "controls.csv", tmp_path)
    render(tmp_path)
    chart = tmp_path / "paired.svg"
    ElementTree.parse(chart)
    assert chart.read_text(encoding="utf8").count("Speed reference") == 2
    assert chart.read_bytes() == (folder / "paired.svg").read_bytes()
