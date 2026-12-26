"""Run the locked M2 reference twice and validate against unused M1 laps."""

import argparse
import json
import subprocess
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from .m1 import GRID, write_csv
from .m1_source import DRIVERS, ROOT, sha
from .m2_calibration import M1, TRAIN, calibrate
from .m2_physics import Vehicle
from .m2_run import Reference, simulate
from .m2_track import DIGEST, MARGIN, Track, source
from .m2_view import render


def validation(rows, held, outside):
    speed = np.interp(GRID, [r["s_m"] for r in rows], [r["speed_mps"] * 3.6 for r in rows])
    time = rows[-1]["t_s"]
    results = []
    for d, driver in DRIVERS.items():
        group = [v for k, v in held.items() if k[0] == d]
        measured, segment, sector = zip(*group, strict=True)
        rmse = np.sqrt(np.mean((np.array(measured) - speed) ** 2, axis=1))
        results.append(
            {
                "driver": driver,
                "n": len(group),
                "rmse_kmh": np.median(rmse),
                "segment_s": np.median(segment),
                "segment_error_s": time - np.median(segment),
                "s1_s": np.median(sector),
                "hybrid_error_s": time + outside - np.median(sector),
                "segment_p10_s": np.percentile(segment, 10),
                "segment_p90_s": np.percentile(segment, 90),
                "s1_p10_s": np.percentile(sector, 10),
                "s1_p90_s": np.percentile(sector, 90),
            }
        )
    return results, speed


def run(v1):
    track = Track(source())
    car = Vehicle()
    meta, band, held = calibrate(v1)
    policy = Reference(track, car, band)
    rows, times = simulate(track, car, policy, meta["entry_mps"])
    _, fine = simulate(track, car, policy, meta["entry_mps"], 0.005)
    difference = 100 * abs(times[-1] - fine[-1]) / fine[-1]
    if difference >= 0.5:
        raise ValueError("Timestep convergence failed")
    results, speed = validation(rows, held, meta["outside_s"])
    out = ROOT / "runs" / datetime.now(UTC).strftime("M2-%Y%m%dT%H%M%S.%fZ")
    out.mkdir(parents=True)
    write_csv(out / "trajectory.csv", rows)
    write_csv(out / "validation.csv", results)
    hold = np.percentile([v[0] for v in held.values()], [10, 50, 90], axis=0)
    profiles = [
        {
            "station_m": m,
            "sim_kmh": v,
            "train_p10_kmh": a,
            "train_p50_kmh": b,
            "train_p90_kmh": c,
            "held_p10_kmh": x,
            "held_p50_kmh": y,
            "held_p90_kmh": z,
        }
        for m, v, (a, b, c), (x, y, z) in zip(GRID, speed, band.T, hold.T, strict=True)
    ]
    write_csv(out / "profiles.csv", profiles)
    # Retain transformed coordinates in the local run only.
    write_csv(
        out / "corridor.csv",
        [
            {
                "station_m": s,
                "x_m": x,
                "y_m": y,
                "left_x": lx,
                "left_y": ly,
                "right_x": rx,
                "right_y": ry,
            }
            for s, (x, y), (lx, ly), (rx, ry) in zip(
                track.stations, track.center(track.stations), track.left, track.right, strict=True
            )
        ],
    )
    report = {
        "run": out.name,
        "kind": "simulated",
        "geometry": "Monza-inspired",
        "source_sha256": DIGEST,
        "m1_sha256": sha(M1.read_bytes()),
        "revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "training": {"drivers": [1, 4], "laps": TRAIN},
        "calibration": meta,
        "vehicle": asdict(car),
        "length_m": track.length,
        "width_m": [min(track.widths), max(track.widths)],
        "margin_m": MARGIN,
        "gates_m": track.gates,
        "gate_times_s": times,
        "fine_gate_times_s": fine,
        "change_pct": difference,
        "min_clearance_m": min(r["clearance_m"] for r in rows),
        "peak_decel_mps2": -min(r["longitudinal_mps2"] for r in rows),
        "peak_drive_mps2": max(r["longitudinal_mps2"] for r in rows),
        "saturated_steps": sum(r["saturated"] for r in rows),
        "hybrid_s1_s": times[-1] + meta["outside_s"],
        "hashes": {
            p.name: sha(p.read_bytes())
            for p in sorted([*ROOT.glob("m2*.py"), ROOT / "requirements.txt", *out.glob("*.csv")])
        },
    }
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    render(out)
    print(out)
    print(times, fine, difference)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v1", type=Path, required=True)
    run(parser.parse_args().v1)
