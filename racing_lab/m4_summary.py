"""Analyze exclusively paired results. Positive time deltas favor the candidate."""

import argparse
import csv
from pathlib import Path

import numpy as np

from .m1 import write_csv
from .m4_design import ALL_SEEDS, STEPS, scenarios


def read(folder):
    cases = scenarios()
    matrix = {}
    with (folder / "scores.csv").open() as stream:
        for row in csv.DictReader(stream):
            key = row["policy"]
            case = int(row["case"])
            if not 1 <= case <= len(cases) or any(
                float(row[k]) != v for k, v in cases[case - 1].items()
            ):
                raise ValueError("Unpaired input")
            if row["valid"] not in ("True", "False") or case in matrix.setdefault(key, {}):
                raise ValueError("Duplicate case or missing validity")
            valid = row["valid"] == "True"
            values = [
                float(row[k]) if valid else np.nan
                for k in ("seconds", "clearance_m", "exit_kmh", "turn1_s", "turn2_s")
            ]
            if valid and not (
                np.isfinite(values).all()
                and 0 < values[3] < values[4] < values[0] <= 30
                and values[1] >= 0
            ):
                raise ValueError("Inconsistent score")
            matrix[key][case] = values
    expected = {"optimized"} | {
        f"{ref}-{seed}-{step}" for ref in (0, 1) for seed in ALL_SEEDS for step in STEPS
    }
    if set(matrix) != expected or any(len(group) != len(cases) for group in matrix.values()):
        raise ValueError("Incomplete evaluation")
    return {key: np.array([group[c["case"]] for c in cases]) for key, group in matrix.items()}


def pair(a, b):
    valid_a = np.isfinite(a)
    valid_b = np.isfinite(b)
    diffs = a - b
    both = diffs[np.isfinite(diffs)]
    q = np.percentile(both, [25, 50, 75]) if len(both) else [None] * 3
    return {
        "n": len(a),
        "baseline_valid": int(valid_a.sum()),
        "policy_valid": int(valid_b.sum()),
        "both": len(both),
        "baseline_only": int((valid_a & ~valid_b).sum()),
        "policy_only": int((valid_b & ~valid_a).sum()),
        "neither": int((~valid_a & ~valid_b).sum()),
        "wins": int((both > 0).sum()),
        "q25_s": q[0],
        "median_s": q[1],
        "q75_s": q[2],
        "penalized_s": np.mean(np.nan_to_num(a, nan=30) - np.nan_to_num(b, nan=30)),
    }


def bootstrap(delta):
    # One index vector per replicate across all seeds, including missing outcomes.
    rng = np.random.default_rng(41028)
    draws = []
    for _ in range(100):
        ids = rng.integers(delta.shape[1], size=(100, delta.shape[1]))
        draws.extend(np.median(np.nanmedian(delta[:, ids], axis=2), axis=0))
    return np.percentile(draws, [2.5, 97.5])


def med(values):
    return np.nanmedian(values) if np.isfinite(values).any() else None


def summarize(folder, out):
    matrix = read(folder)
    base = matrix["optimized"]
    results = []
    groups = []
    slices = []
    for ref in (0, 1):
        for step in STEPS:
            arm = {"reference": ref, "steps": step}
            policy = np.stack([matrix[f"{ref}-{seed}-{step}"] for seed in ALL_SEEDS])
            for seed, trial in zip(ALL_SEEDS, policy, strict=True):
                result = pair(base[:, 0], trial[:, 0])
                mask = np.isfinite(base[:, 0] + trial[:, 0])
                results.append(
                    {
                        **arm,
                        "seed": seed,
                        **result,
                        "paired_exit_kmh": med(trial[mask, 2]),
                        "paired_baseline_exit_kmh": med(base[mask, 2]),
                        "paired_clearance_m": med(trial[mask, 1]),
                        "paired_baseline_clearance_m": med(base[mask, 1]),
                    }
                )
            delta = base[:, 0] - policy[:, :, 0]
            valid = np.isfinite(policy[:, :, 0])
            by_seed = np.nanmedian(delta, axis=1)
            lo, hi = bootstrap(delta)
            groups.append(
                dict(
                    **arm,
                    cases=len(base),
                    valid=int(valid.sum()),
                    matched=int(np.isfinite(delta).sum()),
                    median_s=np.median(by_seed),
                    low_s=lo,
                    high_s=hi,
                    min_seed_s=min(by_seed),
                    max_seed_s=max(by_seed),
                    penalized_s=np.mean(
                        np.nan_to_num(base[:, 0], nan=30) - np.nan_to_num(policy[:, :, 0], nan=30)
                    ),
                )
            )
            for field, cut in [
                ("grip_scale", (0.96, 1.02)),
                ("speed_delta_mps", (-1, 1)),
                ("lateral_m", (-0.5, 0.5)),
            ]:
                classes = np.digitize([c[field] for c in scenarios()], cut)
                for i, level in enumerate(("low", "mid", "high")):
                    mask = classes == i
                    slices.append(
                        dict(
                            **arm,
                            factor=field,
                            level=level,
                            cases=int(mask.sum()),
                            baseline_valid=int(np.isfinite(base[mask, 0]).sum()),
                            valid=int(valid[:, mask].sum()),
                            matched=int(np.isfinite(delta[:, mask]).sum()),
                            median_s=med(delta[:, mask]),
                        )
                    )
    progression = []
    for ref in (0, 1):
        for seed in ALL_SEEDS:
            early, late = [matrix[f"{ref}-{seed}-{s}"] for s in STEPS]
            mask = np.isfinite(early[:, 0] + late[:, 0])
            diff = late[mask] - early[mask]
            progression.append(
                dict(
                    reference=ref,
                    seed=seed,
                    **pair(early[:, 0], late[:, 0]),
                    approach_loss_s=med(diff[:, 3]),
                    turns_loss_s=med(diff[:, 4] - diff[:, 3]),
                    exit_loss_s=med(diff[:, 0] - diff[:, 4]),
                )
            )
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in [
        ("seeds", results),
        ("summary", groups),
        ("slices", slices),
        ("progression", progression),
    ]:
        write_csv(out / f"{name}.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    summarize(args.folder, args.output)
