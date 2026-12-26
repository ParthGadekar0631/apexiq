"""Render M3 checkpoint history from scores without geometry or model files."""

import argparse
import csv
from pathlib import Path

import numpy as np


def chart(folder):
    with (folder / "scores.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if float(r["dt"]) == 0.01]
    base = float(next(r["seconds"] for r in rows if r["policy"] == "optimized"))
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="525" viewBox="0 0 960 525">',
        '<rect width="100%" height="100%" fill="#0b1421"/><g font-family="Segoe UI,Arial,sans-serif" fill="#afc5da">',
    ]

    def label(x, y, text, size=15, color="#afc5da"):
        parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}">{text}</text>')

    def path(xy, color, width, fill="none"):
        coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in xy)
        parts.append(
            f'<polyline points="{coords}" fill="{fill}" stroke="{color}" stroke-width="{width}"/>'
        )

    label(42, 38, "APEXIQ    /    RACING LAB     +     M3     /     SIMULATED", 15, "#52e8b4")
    label(42, 82, "Time lost to the optimized controller", 31, "white")
    label(
        42, 114, "Median and range across three seeds   •   Same flying start   •   Lower is faster"
    )
    label(43, 152, "PPO", 16, "#65caff")
    label(135, 152, "PPO with speed reference", 16, "#ffb362")
    label(610, 152, f"Optimized controller    {base:.3f} s", 16, "#52e8b4")
    x = np.linspace(112, 900, 10)
    for i, m in enumerate(x):
        label(m - 14, 455, f"{25 * (i + 1)}k")
    for ms in (0, 50, 100, 150, 200):
        y = 408 - ms * 1.1
        label(36, y + 5, f"{ms} ms")
        path([(112, y), (900, y)], "#52e8b4" if ms == 0 else "#324554", 1)
    for name, color in [("ppo", "#65caff"), ("ppo_ref", "#ffb362")]:
        series = []
        for n in range(25000, 250001, 25000):
            group = [r for r in rows if r["policy"] == name and int(r["steps"]) == n]
            if len(group) != 3 or not all(r["valid"] == "True" for r in group):
                raise ValueError("Chart requires all three valid seeds at every checkpoint")
            series.append(sorted(408 - 1100 * (float(r["seconds"]) - base) for r in group))
        top, mid, bot = np.array(series).T
        parts.append('<g opacity=".14">')
        path(list(zip(x, top, strict=True)) + list(zip(x, bot, strict=True))[::-1], color, 0, color)
        parts.append("</g>")
        path(zip(x, mid, strict=True), color, 3)
        for px, py in zip(x, mid, strict=True):
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4" fill="{color}"/>')
    label(
        112,
        497,
        "Training steps per policy    /    25,000-step checkpoints    /    Monza-inspired chicane",
    )
    (folder / "history.svg").write_bytes(("\n".join([*parts, "</g></svg>"]) + "\n").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    chart(parser.parse_args().folder)
