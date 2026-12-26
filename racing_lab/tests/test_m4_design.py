from racing_lab.m4_design import scenarios


def test_unique_scenarios():
    cases = scenarios()
    assert cases == scenarios()
    assert (
        len({(r["grip_scale"], r["speed_delta_mps"], r["lateral_m"]) for r in cases})
        == len(cases)
        == 120
    )
    assert all(
        0.90 <= r["grip_scale"] <= 1.06
        and abs(r["speed_delta_mps"]) <= 3
        and abs(r["lateral_m"]) <= 1.4
        for r in cases
    )
