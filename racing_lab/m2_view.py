"""Render a local track inspection and a shareable speed comparison from a run."""

import argparse
import json
from pathlib import Path

import numpy as np


def render(folder):
    def read(name):
        return np.genfromtxt(folder / name, delimiter=",", names=True)

    report = json.loads((folder / "report.json").read_bytes())
    data = read("profiles.csv")
    track = read("corridor.csv")
    run = read("trajectory.csv")
    ink = "#edf6ff"
    blue = "#65caff"
    green = "#51e8b4"
    muted = "#aac0d7"
    parts = ['<g font-family="Segoe UI,Arial,sans-serif">']

    def label(x, y, text, size=15, color=muted):
        parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}">{text}</text>')

    def path(points, color, width=2, fill="none"):
        coords = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        parts.append(
            f'<polyline points="{coords}" fill="{fill}" stroke="{color}" stroke-width="{width}"/>'
        )

    def save(name, h):
        header = f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{h}" viewBox="0 0 1000 {h}"><rect width="100%" height="100%" fill="#0b1421"/>'
        (folder / name).write_bytes(("\n".join([header, *parts, "</g></svg>"]) + "\n").encode())

    label(44, 38, "APEXIQ    /    RACING LAB     +     M2     /     MONZA-INSPIRED", 16, green)
    label(44, 88, "First chicane   /   speed comparison", 32, ink)
    label(44, 123, "Simulated reference", 17, green)
    label(265, 123, "Held-out telemetry    •    median and 10th–90th percentiles", 17, blue)

    def sx(m):
        return 95 + (m - 450) * 1.12

    for kmh in range(50, 351, 50):
        y = 510 - kmh
        label(45, y + 5, kmh)
        path([(95, y), (935, y)], "#283950", 1)
    for m in range(450, 1201, 150):
        label(sx(m) - 14, 495, m)
    for name, m in zip(["T1", "T2"], report["gates_m"][1:3], strict=True):
        path([(sx(m), 159), (sx(m), 460)], "#7f96ac", 1)
        label(sx(m) - 9, 151, name)

    def curve(column):
        return [(sx(m), 510 - v) for m, v in zip(data["station_m"], data[column], strict=True)]

    path(curve("held_p10_kmh") + curve("held_p90_kmh")[::-1], "none", 0, "#255172")
    path(curve("held_p50_kmh"), blue, 3)
    path(curve("sim_kmh"), green, 3)
    label(
        44,
        537,
        "Speed in km/h    /    estimated metres from timing line    /    19 held-out laps",
        16,
    )
    save("speed.svg", 565)
    label(44, 605, "Turn 1   →   Turn 2", 28, ink)
    label(
        44,
        639,
        "Estimated road edges   /   simulated rear axle in green   /   travel left to right",
    )

    def xy(x, y):
        return 70 + 8 * (x - 880), 755 - 8 * y

    track = track[(track["station_m"] >= 880) & (track["station_m"] <= 1020)]
    edges = [[xy(r[key + "_x"], r[key + "_y"]) for r in track] for key in ("left", "right")]
    path(edges[0] + edges[1][::-1], "#8ba2ba", 2, "#283950")
    for m in report["gates_m"][1:3]:
        i = np.argmin(abs(track["station_m"] - m))
        path([edge[i] for edge in edges], blue, 3)
    path([xy(r["x_m"], r["y_m"]) for r in run if 880 <= r["s_m"] <= 1020], green, 3)
    label(70, 890, "T1    /    right", 20, blue)
    label(615, 870, "T2    /    left", 20, blue)
    label(
        44,
        1140,
        "Geometry    •    TUMFTM racetrack database    /    © OpenStreetMap contributors    /    illustrative edges",
        14,
    )
    save("chicane.svg", 1170)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    render(parser.parse_args().folder)
