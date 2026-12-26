"""Small M3 baseline check. Independent of the training and scoring loops."""

from dataclasses import replace
from datetime import UTC, datetime
from itertools import product

from .m1 import write_csv
from .m1_source import ROOT
from .m2_physics import Vehicle
from .m2_run import simulate
from .m3_env import Chicane
from .m3_evaluate import Controller


def main():
    env = Chicane()
    rows = []
    for scale, change in product((0.98, 1.0, 1.02), (-1.0, 0.0, 1.0)):
        car = replace(Vehicle(), mu=Vehicle().mu * scale)
        # Controller has no privileged knowledge of the perturbed friction.
        row = {"grip_scale": scale, "speed_change_mps": change, "valid": False}
        try:
            trace, gates = simulate(env.track, car, Controller(env), env.initial[3] + change)
            row.update(
                valid=True, seconds=gates[-1], clearance_m=min(r["clearance_m"] for r in trace)
            )
        except ValueError as exc:
            row["reason"] = str(exc)
        rows.append(row)
    out = ROOT / "runs" / datetime.now(UTC).strftime("M3-probe-%Y%m%dT%H%M%S.%fZ")
    out.mkdir(parents=True)
    write_csv(out / "baseline.csv", rows)
    print(out)
    print((out / "baseline.csv").read_text())


if __name__ == "__main__":
    main()
