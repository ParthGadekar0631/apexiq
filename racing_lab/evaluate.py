"""Reproduce the synthetic M0 experiment. No training or notebook execution."""

import argparse
import csv
import hashlib
import json
import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from .policy import NOTEBOOK_SHA, WEIGHTS_SHA, FrozenDQN, checked_bytes
from .synthetic import RaceCar, RaceTrack

ROOT = Path(__file__).resolve().parent
SEEDS = range(21, 27)
LIMIT = 650


def heading(state):
    # Pick the turn nearest to the current tangent. Error is in half turns.
    error = state[6] * np.pi
    threshold = RaceCar.steering / 2
    return 0 if error > threshold else 2 if error < -threshold else 1


def episode(car, start, policy, limit=LIMIT):
    state = car.reset(start * np.pi / 2)
    first = None
    total = 0.0
    for _ in range(limit):
        state, reward, crashed, truncated = car.step(policy(state))
        total += reward
        if car.laps and first is None and not crashed:
            first = car.steps
        if crashed or truncated:
            break
    return {
        "first_lap_step": first,
        "steps": car.steps,
        "laps": car.laps,
        "progress_laps": float(car.progress / (2 * np.pi)),
        "reward": total,
        "crashed": car.crashed,
        "timeout": first is None and not car.crashed,
    }


def evaluate(model):
    for seed in SEEDS:
        track = RaceTrack(seed)
        for start in range(4):
            rng = np.random.default_rng([seed, start])
            for name, policy in (
                ("dqn", model),
                ("heading", heading),
                ("random", lambda _, rng=rng: int(rng.integers(3))),
            ):
                yield dict(
                    seed=seed,
                    start_deg=start * 90,
                    policy=name,
                    **episode(RaceCar(track), start, policy),
                )


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notebook", type=Path, required=True)
    parser.add_argument("--weights", type=Path, required=True)
    args = parser.parse_args()
    checked_bytes(args.notebook, NOTEBOOK_SHA)
    model = FrozenDQN(checked_bytes(args.weights, WEIGHTS_SHA))
    run = datetime.now(UTC).strftime("%Y%m%dT%H%M%S.%fZ")
    rows = list(evaluate(model))
    folder = ROOT / "runs" / run
    folder.mkdir(parents=True)
    output = folder / "episodes.csv"
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, capture_output=True, check=True
    ).stdout.strip()
    meta = {
        "run_utc": run,
        "kind": "simulated",
        "revision": revision,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "notebook_sha256": NOTEBOOK_SHA,
        "weights_sha256": WEIGHTS_SHA,
        "file_sha256": {
            p.name: digest(p)
            for p in [ROOT / "requirements.txt", *sorted(ROOT.glob("*.py")), output]
        },
        "limit": LIMIT,
        "seeds": list(SEEDS),
        "random_seed": "default_rng([seed, start_deg // 90])",
    }
    (folder / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(output)
    for name in ("dqn", "heading", "random"):
        group = [row for row in rows if row["policy"] == name]
        print(
            name,
            len(group),
            "runs,",
            sum(r["first_lap_step"] is not None for r in group),
            "completed a lap,",
            sum(r["crashed"] for r in group),
            "crashes,",
            sum(r["timeout"] for r in group),
            "timeouts",
        )


if __name__ == "__main__":
    main()
