"""Monza-inspired geometry. Never treat these estimated edges as 2025 track limits."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import requests
from scipy.interpolate import CubicSpline
from scipy.optimize import brentq
from shapely import LineString, Polygon, prepare

REV = "e59595d1f3573b30d1ded6a08984935b957688e0"
URL = f"https://raw.githubusercontent.com/TUMFTM/racetrack-database/{REV}/tracks/Monza.csv"
DIGEST = "4b5993986e67950df1b89efa03a4df02127f07b7213985917f0bad27ad3d48b6"
CACHE = Path(__file__).parent / "data" / "geometry" / REV
ENTRY, EXIT = 450.0, 1200.0
MARGIN = 0.20


def source():
    data = (CACHE / "Monza.csv").read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("Unverified Monza geometry")
    return np.loadtxt(data.splitlines(), delimiter=",")


def fetch():
    target = CACHE / "Monza.csv"
    if not target.exists():
        response = requests.get(URL, timeout=30)
        response.raise_for_status()
        if hashlib.sha256(response.content).hexdigest() != DIGEST:
            raise ValueError("Unexpected upstream content")
        CACHE.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as f:
            f.write(response.content)
        with (CACHE / "source.json").open("x") as f:
            json.dump(
                {
                    "url": URL,
                    "sha256": DIGEST,
                    "utc": datetime.now(UTC).isoformat(),
                    "status": response.status_code,
                },
                f,
            )


class Track:
    def __init__(self, data):
        if data.shape != (1159, 4) or not np.isfinite(data).all():
            raise ValueError("Invalid track samples")
        points = data[:, :2] - data[0, :2]
        steps = np.linalg.norm(np.roll(points, -1, axis=0) - points, axis=1)
        self.length = float(steps.sum())
        if not 4 < steps.min() <= steps.max() < 6 or abs(self.length - 5793) > 6:
            raise ValueError("Scale or continuity error")
        # Local x points down the approach, local y to driver's left.
        u = points[100] / np.linalg.norm(points[100])
        points = points @ np.array([[u[0], -u[1]], [u[1], u[0]]])
        s = np.r_[0, steps.cumsum()[:-1]]
        self.stations = np.arange(430, 1221, 0.5)
        self.center = CubicSpline(s, points)
        xy = self.center(self.stations)
        tangent = self.center(self.stations, 1)
        tangent /= np.linalg.norm(tangent, axis=1)[:, None]
        normal = np.column_stack([-tangent[:, 1], tangent[:, 0]])
        right, left = [np.interp(self.stations, s, w) for w in data[:, 2:].T]
        if min(right.min(), left.min()) <= 2 or max(right.max(), left.max()) >= 15:
            raise ValueError("Invalid width")
        self.widths = left + right
        self.left = xy + normal * left[:, None]
        self.right = xy - normal * right[:, None]
        road = Polygon(np.vstack([self.left, self.right[::-1]]))
        if not road.is_valid or not LineString(xy).is_simple:
            raise ValueError("Self-intersection")
        self.allowed = road.buffer(-MARGIN)
        if self.allowed.geom_type != "Polygon" or not self.allowed.contains(LineString(xy[2:-2])):
            raise ValueError("Disconnected corridor")
        prepare(self.allowed)
        k = np.gradient(np.unwrap(np.arctan2(tangent[:, 1], tangent[:, 0])), self.stations)
        first, second = self.stations[k.argmin()], self.stations[k.argmax()]
        if not 910 < first < 945 < second < 990 or k.min() >= -0.04 or k.max() <= 0.04:
            raise ValueError("Expected right then left")
        self.gates = (ENTRY, float(first), float(second), EXIT)

    def project(self, xy, previous):
        # Local orthogonal projection prevents jumping onto a nearby section.
        s = previous
        for _ in range(3):
            tangent = self.center(s, 1)
            s += float((xy - self.center(s)) @ tangent / (tangent @ tangent))

        # Fixed-point projection can lag by millimetres at a tight apex.
        # Resolve a disputed crossing against the spline, never relax the gate.
        def residual(station):
            return (xy - self.center(station)) @ self.center(station, 1)

        for gate in self.gates[1:]:
            if abs(s - gate) < 0.1 and (s >= gate) != (residual(gate) >= 0):
                s = brentq(residual, gate - 0.5, gate + 0.5)
        if not np.isfinite(s) or abs(s - previous) > 2:
            raise ValueError("Discontinuous projection")
        return s


if __name__ == "__main__":
    fetch()
    track = Track(source())
    print("Monza-inspired", track.length, track.widths.min(), track.widths.max(), track.gates)
