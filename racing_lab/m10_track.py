"""One speed envelope and one swept-body corridor across both chicanes."""

from types import SimpleNamespace

import numpy as np
import shapely as geo

from .m2_track import MARGIN
from .m3_env import Chicane
from .m3_line import optimize, plan
from .m9_track import Sector as Roggia

ENTRY, EXIT = 450.0, 2400.0


class Sector:
    def __init__(self):
        first, last = Chicane(), Roggia()
        self.initial, self.p = first.initial, first.p
        self.gates = np.r_[first.gates, last.gates[1:]]
        self.track = track = first.track
        cut = np.searchsorted(track.stations, 1200.0)
        for key in ("stations", "left", "right"):
            setattr(
                track,
                key,
                np.concatenate((getattr(track, key)[:cut], getattr(last.track, key)[40:])),
            )
        if not np.all(np.diff(track.stations) == 0.5):
            raise ValueError("Station discontinuity")
        road = geo.Polygon(np.vstack((track.left, track.right[::-1])))
        self.road = road.buffer(-MARGIN)
        if not road.is_valid or self.road.geom_type != "Polygon":
            raise ValueError("Invalid continuous corridor")
        geo.prepare(self.road)
        pts = np.asarray(self.road.exterior.coords)
        self.tree = geo.STRtree(geo.linestrings(np.stack([pts[:-1], pts[1:]], axis=1)))
        # Both optimizer windows return to the same centerline outside their knots.
        xy = optimize(track)
        xy[cut:] = last.table[cut:, :2]
        path = plan(SimpleNamespace(stations=track.stations, center=lambda _: xy), optimized=False)
        self.table = last.table.copy()
        self.table[:cut] = first.table[:cut]
        self.table[:, :4] = path
