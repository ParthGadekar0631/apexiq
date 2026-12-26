"""Offline paired policy comparison and nominal control diagnosis."""

import argparse
import csv
from pathlib import Path

import numpy as np


def render(folder):
    def read(name):
        with (folder / f"{name}.csv").open() as f:
            return list(csv.DictReader(f))

    s = read("summary")
    controls = read("controls")
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="660" viewBox="0 0 960 660">',
        '<rect width="100%" height="100%" fill="#0b1421"/><g font-family="Segoe UI,Arial,sans-serif">',
    ]
    green, blue, orange, white = "#51e8b4", "#6bcaff", "#ffb362", "#f1f5ff"

    def label(x, y, text, size=15, color="#aec4db"):
        parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}">{text}</text>')

    def line(x, y, x2, y2, color, width=1):
        parts.append(
            f'<path d="M{x} {y} L{x2} {y2}" stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>'
        )

    label(42, 38, "APEXIQ    /    RACING LAB     +     M4     /     SIMULATION", 15, green)
    label(42, 86, "Time lost to the optimized controller", 32, white)
    label(
        42,
        120,
        "120 scenarios    /    5 training seeds    /    median paired loss and 95% scenario bootstrap interval",
    )
    label(40, 167, "PPO policy")
    label(730, 167, "Loss")
    label(827, 167, "Valid runs")
    bound = max(abs(float(r[k])) * 1000 for r in s for k in ("low_s", "high_s"))
    factor = 390 / max(1, bound)
    line(307, 175, 307, 351, green)
    for i, row in enumerate(s):
        y = 198 + i * 44
        color = orange if row["reference"] == "1" else blue
        name = "Speed reference" if row["reference"] == "1" else "No reference"
        label(40, y + 5, name + "   /   " + str(int(row["steps"]) // 1000) + "k", 17, color)
        lo, med, hi = [-1000 * float(row[k]) for k in ("high_s", "median_s", "low_s")]
        line(307 + lo * factor, y, 307 + hi * factor, y, color, 4)
        parts.append(f'<circle cx="{307 + med * factor}" cy="{y}" r="6" fill="{white}"/>')
        label(730, y + 5, f"{med:.1f} ms", 16, white)
        label(827, y + 5, row["valid"] + " / 600", 16, white)
    label(286, 377, "0 ms", 14, green)
    label(465, 377, "Slower →")
    line(42, 403, 918, 403, "#29415b")
    label(42, 448, "Where late training lost time", 24, white)
    label(42, 478, "Nominal start    /    median change from 25k to 250k across 10 paired policies")
    for i, title in enumerate(("Steering only", "Pedal only", "Both corrections")):
        group = [r for r in controls if int(r["mode"]) == i + 1]
        times = {(r["reference"], r["seed"], r["steps"]): float(r["seconds"]) for r in group}
        change = 1000 * np.median(
            [v - times[a, b, "25000"] for (a, b, k), v in times.items() if k == "250000"]
        )
        y = 519 + i * 39
        label(42, y + 5, title, 17)
        line(309, y, 309 + change * 4, y, green, 10)
        label(828, y + 5, f"+{change:.1f} ms", 16, white)
    (folder / "paired.svg").write_bytes(("\n".join([*parts, "</g></svg>"]) + "\n").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    render(parser.parse_args().folder)
