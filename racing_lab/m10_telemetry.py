"""Display-only real lap bands and distance-paired simulated speed errors."""

import argparse
import json
from pathlib import Path

import numpy as np

from .m1 import write_csv
from .m9_bands import bands

GRID = np.arange(450, 2401, 10)


def compare(data):
    for run in data["runs"]:
        trace = np.array(run["variants"]["noisy"]["frames"])
        speed = np.interp(GRID, trace[:, 1], 3.6 * trace[:, 5])
        brake = np.interp(GRID, trace[:, 1], trace[:, 7]) < -0.16
        for driver, signal in data["derived"].items():
            v = np.array(signal["speed"])
            np.testing.assert_array_equal(v[:, 0], GRID)
            observed = np.array(signal["brake"])[:, 2] > 0
            for name, lo, hi in [
                ("rettifilo", 450, 1200),
                ("curva", 1200, 1800),
                ("roggia", 1800, 2401),
            ]:
                mask = (GRID >= lo) & (GRID < hi)
                residual = speed[mask] - v[mask, 2]
                yield {
                    "case": run["case"],
                    "seed": run["seed"],
                    "driver": driver,
                    "sector": name,
                    "bins": int(mask.sum()),
                    "speed_mae_kmh": float(abs(residual).mean()),
                    "bias_kmh": float(residual.mean()),
                    "brake_agreement": float((observed[mask] == brake[mask]).mean()),
                }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--v1", type=Path)
    source.add_argument("--replay", type=Path)
    args = p.parse_args()
    if args.v1:
        write_csv(args.folder / "bands.csv", bands(args.v1, GRID))
    else:
        replay = json.loads(args.replay.read_bytes())
        if replay["run"] != args.folder.name:
            raise ValueError("Wrong replay")
        write_csv(args.folder / "telemetry.csv", list(compare(replay)))
