"""A single half-metre road table from the Rettifilo approach past Lesmo 2."""

from types import SimpleNamespace

import numpy as np
import shapely as geo

from .m2_track import MARGIN, source
from .m3_line import plan
from .m11_physics import configure
from .m11_score import sector

ENTRY, EXIT = 450.0, 3150.0


class Lesmo:
    def __init__(self):
        base = sector()
        self.initial, self.p = base.initial.copy(), base.p.copy()
        center = base.track.center
        s = np.arange(430.0, EXIT + 151, 0.5)
        xy = center(s)
        t = center(s, 1)
        t /= np.linalg.norm(t, axis=1)[:, None]
        normal = np.column_stack((-t[:, 1], t[:, 0]))
        right, left = [np.interp(s, center.x, w) for w in source()[:, 2:].T]
        self.track = SimpleNamespace(
            stations=s,
            center=center,
            left=xy + normal * left[:, None],
            right=xy - normal * right[:, None],
        )
        road = geo.Polygon(np.vstack([self.track.left, self.track.right[::-1]]))
        self.road = road.buffer(-MARGIN)
        if (
            not road.is_valid
            or self.road.geom_type != "Polygon"
            or not self.road.contains(geo.LineString(xy[2:-2]))
        ):
            raise ValueError("Broken Lesmo corridor")
        geo.prepare(self.road)
        pts = np.asarray(self.road.exterior.coords)
        self.tree = geo.STRtree(geo.linestrings(np.stack([pts[:-1], pts[1:]], axis=1)))
        k = np.gradient(np.unwrap(np.arctan2(t[:, 1], t[:, 0])), s)
        turns = [
            s[np.argmin(np.where((s > lo) & (s < hi), k, np.inf))]
            for lo, hi in [(2450, 2690), (2780, 2980)]
        ]
        if turns != [2602.0, 2872.0]:
            raise ValueError("Unexpected Lesmo geometry")
        self.gates = np.r_[base.gates, turns, EXIT]
        line = xy.copy()
        cut = np.searchsorted(s, 2400.0)
        line[:cut] = base.table[:cut, :2]
        path = plan(SimpleNamespace(stations=s, center=lambda _: line), optimized=False)
        self.table = np.column_stack(
            [path, xy, t, self.track.left, self.track.right, np.zeros(len(s))]
        )
        configure(self, *base.p[[5, 6, 12]])
        v = self.table[:, 2].copy()
        self.table[:-8, 2] += np.clip((v[:-8] - 28) / 15, 0, 1) * np.minimum(0, v[8:] - v[:-8])
