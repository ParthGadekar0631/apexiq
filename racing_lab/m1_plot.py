"""Standalone SVG comparison and local raw-lap overlays. No web dependencies."""

import numpy as np

COLORS = {"VER": "#63cfff", "NOR": "#ffad56", "PIA": "#61e4af"}
AXES = [
    ("Speed", "km/h", 50, 350),
    ("Brake", "off / on", 0, 100),
    ("Throttle", "%", 0, 100),
    ("Gear", "selected", 1, 8),
    ("Elapsed", "s from line", 0, 21),
]


def chart(grid, bands, count, onsets, lap=None):
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1100" width="1080" height="1100" role="img" aria-label="2025 Monza first chicane telemetry comparison">',
        '<rect width="100%" height="100%" fill="#0b131e"/>',
        '<g font-family="Segoe UI,Arial,sans-serif" fill="#ecf4ff">',
    ]

    def label(x, y, text, size=14, color="#aec0d6", weight=400):
        parts.append(
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}">{text}</text>'
        )

    def x(m):
        return 162 + (m - 450) * 1.14

    label(
        34, 39, "APEXIQ    /    RACING LAB      +      MONZA  2025    /    RACE", 14, "#61e4af", 700
    )
    label(34, 87, "First chicane", 36, "white", 700)
    detail = (
        f"{count} matched laps per driver    /    median and middle 50%"
        if lap is None
        else f"Lap {lap}    /    measured samples on a derived distance axis"
    )
    label(35, 119, detail, 16)
    label(35, 160, "Brake onset", 18, "white", 600)
    label(35, 184, "Last off to first on")
    label(35, 205, "Median bounds" if lap is None else "Sample bounds")
    for j, (name, (lo, hi)) in enumerate(onsets.items()):
        color = COLORS[name]
        label(645 + j * 143, 80, name, 18, color, 700)
        y = 150 + j * 28
        label(268, y + 5, name, 14, color, 700)
        left = 340 + (lo - 680) * 3.5
        right = 340 + (hi - 680) * 3.5
        parts.append(
            f'<path d="M{left} {y} H{right}" stroke="{color}" stroke-width="7" stroke-linecap="round"/>'
        )
        label(820, y + 5, f"{lo:.0f} – {hi:.0f} m", 15, color, 600)
    for j, (title, unit, low, high) in enumerate(AXES):
        top = 260 + j * 150
        bottom = top + 116
        label(34, top + 39, title, 18, "white", 600)
        label(34, top + 62, unit, 13)
        for m in range(450, 1201, 150):
            parts.append(f'<path d="M{x(m)} {top} v116" stroke="#243346"/>')
            if j == 4:
                label(x(m) - 11, bottom + 25, m)
        for edge, v in [(top, high), (bottom, low)]:
            label(125, edge + 4, ("on" if v else "off") if j == 1 else v, 13)
            parts.append(f'<path d="M162 {edge} h855" stroke="#354557"/>')
        for name, values in bands.items():
            color = COLORS[name]
            if lap is not None:
                for p in values:
                    if 450 <= p[0] <= 1200:
                        cy = bottom - 116 * (p[j + 1] - low) / (high - low)
                        parts.append(
                            f'<circle cx="{x(p[0]):.1f}" cy="{cy:.1f}" r="2.5" fill="{color}"/>'
                        )
                continue
            lines = []
            for series in values:
                points = []
                prev = None
                for m, v in zip(grid, series[:, j], strict=True):
                    cy = bottom - 116 * (v - low) / (high - low)
                    if j in (1, 3) and prev is not None:
                        points.append(f"{x(m):.1f},{prev:.1f}")
                    points.append(f"{x(m):.1f},{cy:.1f}")
                    prev = cy
                lines.append(points)
            area = " ".join(lines[0] + lines[2][::-1])
            path = " ".join(lines[1])
            parts.append(
                f'<polygon points="{area}" fill="{color}" opacity=".16"/><polyline points="{path}" stroke="{color}" fill="none" stroke-width="2.2"/>'
            )
    label(162, 1040, "Estimated metres from timing line    /    450–1,200 m", 16, "white", 600)
    label(
        162,
        1071,
        "Derived from OpenF1    •    Dry medium tyres    •    2 s traffic screen    •    Brake is binary",
    )
    return "\n".join([*parts, "</g></svg>"])


def render(out, grid, bands, raw, matrix):
    def bounds(n):
        return {r["driver"]: (r["brake_lo_m"], r["brake_hi_m"]) for r in matrix if r["lap"] == n}

    all_bounds = {n: bounds(n) for n in raw}
    medians = {name: np.median([b[name] for b in all_bounds.values()], axis=0) for name in bands}
    (out / "comparison.svg").write_text(chart(grid, bands, len(raw), medians), encoding="utf8")
    for n, samples in raw.items():
        (out / f"lap-{n}.svg").write_text(
            chart(grid, samples, len(raw), all_bounds[n], n), encoding="utf8"
        )
