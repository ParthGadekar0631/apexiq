import os
from dataclasses import replace
from math import cos, sin
from pathlib import Path

import numpy as np
import pytest

from racing_lab import m2_run
from racing_lab.m2_physics import State, Vehicle
from racing_lab.m3_evaluate import Controller
from racing_lab.m4_replay import Replay, verify


@pytest.mark.skipif("M4_RUN" not in os.environ, reason="local checkpoints required")
def test_original_m2_parity(monkeypatch):
    paths = verify(Path(os.environ["M4_RUN"]))
    replay = Replay()
    env = replay.env
    for key, offset, scale, change in [
        (None, 0.0, 1.0, 0.0),
        ("0-21-250000", 0.75, 1.03, 2.0),
        ("1-63-25000", -1.0, 0.90, -2.0),
    ]:
        path = paths[key] if key else None
        case = {"grip_scale": scale, "lateral_m": offset, "speed_delta_mps": change}
        result = replay.score(case, replay.model(path), 3 if key else 0)

        def shifted(x, y, yaw, v, shift=offset):
            return State(x - shift * sin(yaw), y + shift * cos(yaw), yaw, v)

        monkeypatch.setattr(m2_run, "State", shifted)
        try:
            rows, t = m2_run.simulate(
                env.track,
                replace(Vehicle(), mu=1.93 * scale),
                Controller(env, path),
                env.initial[3] + change,
            )
        except ValueError as exc:
            assert not result["valid"] and result["reason"] == "boundary"
            assert f"{result['failure_m']:.2f}" in str(exc)
            continue
        assert result["valid"]
        np.testing.assert_allclose(
            [result["turn1_s"], result["turn2_s"], result["seconds"]], t[1:], atol=1e-8, rtol=0
        )
        assert result["clearance_m"] == pytest.approx(min(r["clearance_m"] for r in rows), abs=1e-8)
        assert result["exit_kmh"] == pytest.approx(rows[-1]["speed_mps"] * 3.6, abs=1e-8)
