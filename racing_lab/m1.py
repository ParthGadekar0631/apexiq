"""Audit, align and compare one or three Monza Race snapshots offline."""

import argparse
import csv
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from .m1_plot import render
from .m1_quality import LENGTH, WINDOW, eligible, screen
from .m1_source import DATA, DRIVERS, ROOT, V1_RUN, context, load, sha

GRID = np.arange(450, 1201, 10)
METRICS = ("speed", "brake", "throttle", "gear", "elapsed")


def profile(trace, anchor):
    m = trace["raw_m"] * (anchor / trace["sector"])
    if m[0] > GRID[0] or m[-1] < GRID[-1]:
        raise ValueError("Incomplete segment")
    samples = trace["samples"]
    raw = np.array(
        [
            [r["speed"], r["brake"], r["throttle"], r["n_gear"], t]
            for r, t in zip(samples, trace["t"], strict=True)
        ]
    )
    # Brake and gear are observations, never fractional controls.
    nearest = np.abs(m[:, None] - GRID).argmin(axis=0)
    values = raw[nearest].copy()
    for col in (0, 2, 4):
        values[:, col] = np.interp(GRID, m, raw[:, col])
    i = trace["index"]
    metrics = {
        "brake_lo_m": m[i],
        "brake_hi_m": m[i + 1],
        "brake_lo_s": raw[i, 4],
        "brake_hi_s": raw[i + 1, 4],
        "approach_kmh": values[0, 0],
        "minimum_sample_kmh": min(raw[(m >= GRID[0]) & (m <= GRID[-1]), 0]),
        "exit_kmh": values[-1, 0],
        "segment_s": values[-1, 4] - values[0, 4],
        "max_nearest_age_s": max(abs(raw[nearest, 4] - values[:, 4])),
    }
    return metrics, values, np.column_stack([m, raw])


def write_csv(path, rows):
    with path.open("x", newline="", encoding="utf8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=list(dict.fromkeys(k for row in rows for k in row)),
            lineterminator="\n",
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {k: round(float(v), 5) if isinstance(v, float) else v for k, v in row.items()}
            )


def matched(screens, cut):
    return sorted(
        set.intersection(
            *[{r["lap"] for r in rows if eligible(r, cut)} for rows, _, _ in screens.values()]
        )
    )


def summarize(screens):
    # Fix the common sector scale using only clean Verstappen laps.
    rows, traces, _ = screens[1]
    anchors = [
        traces[r["lap"]]["sector"] * LENGTH / traces[r["lap"]]["lap"] for r in rows if eligible(r)
    ]
    if len(anchors) < 5:
        raise ValueError("Insufficient Verstappen laps for sector anchor")
    anchor = float(np.median(anchors))
    waterfall = []
    matrix = []
    summary = []
    bands = {}
    raw = {}
    common = {cut: matched(screens, cut) for cut in (1, 2, 3)}
    for d, (rows, traces, _) in screens.items():
        name = DRIVERS[d]
        candidates = [r for r in rows if r["lap"] in WINDOW]
        quality = [r for r in candidates if not r["reasons"]]
        known = [r for r in quality if r["traffic"] != "unknown"]
        waterfall.append(
            dict(
                driver=name,
                total=len(rows),
                window=len(candidates),
                quality=len(quality),
                traffic_known=len(known),
                **{f"eligible_{c}s": sum(eligible(r, c) for r in rows) for c in common},
                **{f"matched_{c}s": len(ns) for c, ns in common.items()},
            )
        )
        aligned = {}
        for r in rows:
            n = r["lap"]
            result = {
                **r,
                "reasons": "|".join(dict.fromkeys(r["reasons"])),
                "eligible_2s": eligible(r),
                "matched_2s": n in common[2],
            }
            if n in traces and not r["reasons"]:
                metrics, values, samples = profile(traces[n], anchor)
                result.update(metrics)
                aligned[n] = (metrics, values)
                if n in common[2]:
                    raw.setdefault(n, {})[name] = samples
            matrix.append(result)
        for cut, ns in common.items():
            if len(ns) < 5:
                continue
            for key in aligned[ns[0]][0]:
                vals = [aligned[n][0][key] for n in ns]
                q1, median, q3 = np.percentile(vals, [25, 50, 75])
                summary.append(
                    {
                        "driver": name,
                        "cut_s": cut,
                        "n": len(ns),
                        "metric": key,
                        "q1": q1,
                        "median": median,
                        "q3": q3,
                    }
                )
            if cut == 2:
                values = [aligned[n][1] for n in ns]
                bands[name] = np.percentile(values, [25, 50, 75], axis=0, method="nearest")
    return anchor, waterfall, matrix, summary, bands, raw


def run(v1, folders):
    ctx = context(v1)
    if len(folders) not in (1, 3):
        raise ValueError("Provide VER only or VER NOR PIA in order")
    screens = {}
    sources = {}
    for d, folder in zip(list(DRIVERS)[: len(folders)], folders, strict=True):
        screens[d] = screen(ctx, load(folder, d), d)
        sources[DRIVERS[d]] = json.loads((folder / "ready.json").read_bytes())
    anchor, waterfall, matrix, summary, bands, raw = summarize(screens)
    out = ROOT / "runs" / datetime.now(UTC).strftime("M1-%Y%m%dT%H%M%S.%fZ")
    out.mkdir(parents=True)
    write_csv(out / "waterfall.csv", waterfall)
    write_csv(out / "laps.csv", matrix)
    if summary:
        write_csv(out / "summary.csv", summary)
    if bands:
        render(out, GRID, bands, raw, matrix)
        write_csv(
            out / "bands.csv",
            [
                {"driver": name, "distance_m": x, "metric": metric, "q1": q, "median": med, "q3": h}
                for name, band in bands.items()
                for i, x in enumerate(GRID)
                for j, metric in enumerate(METRICS)
                for q, med, h in [band[:, i, j]]
            ],
        )
    meta = {
        "kind": "derived",
        "session": 9912,
        "run_id": out.name,
        "v1": V1_RUN,
        "sources": sources,
        "duplicates": {d: s[2] for d, s in screens.items()},
        "sector_anchor_m": anchor,
        "matched": matched(screens, 2),
        "status": "supported" if bands else "insufficient",
        "revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "hashes": {
            p.name: sha(p.read_bytes())
            for p in sorted(
                [
                    *ROOT.glob("m1*.py"),
                    ROOT / "requirements.txt",
                    *out.glob("*.csv"),
                    *out.glob("*.svg"),
                ]
            )
        },
    }
    (out / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(out)
    print(*waterfall, sep="\n")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v1", type=Path, required=True)
    parser.add_argument("snapshots", nargs="+")
    args = parser.parse_args()
    run(args.v1, [DATA / s for s in args.snapshots])
