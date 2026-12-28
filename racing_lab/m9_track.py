"""Physical lap stations for the Curva Grande and Roggia transfer experiment."""

from types import SimpleNamespace

import numpy as np
import shapely as geo

from .m2_physics import Vehicle
from .m2_track import MARGIN, Track, source
from .m3_env import parameters
from .m3_line import plan

ENTRY, EXIT = 1200.0, 2400.0
GATES = (ENTRY, 1800.0, 2147.5, 2192.0, EXIT)


class Sector:
    def __init__(self):
        data = source()
        center = Track(data).center
        # Leave extra road for the entire car and M3's 140 m lookahead.
        s = np.arange(1180.0, 2551.0, 0.5)
        xy = center(s)
        tangent = center(s, 1)
        tangent /= np.linalg.norm(tangent, axis=1)[:, None]
        normal = np.column_stack((-tangent[:, 1], tangent[:, 0]))
        right, left = [np.interp(s, center.x, w) for w in data[:, 2:].T]
        track = SimpleNamespace(
            center=center,
            stations=s,
            left=xy + normal * left[:, None],
            right=xy - normal * right[:, None],
        )
        road = geo.Polygon(np.vstack((track.left, track.right[::-1])))
        if not road.is_valid or not geo.LineString(xy).is_simple:
            raise ValueError("Invalid corridor")
        track.allowed = road.buffer(-MARGIN)
        if track.allowed.geom_type != "Polygon" or not track.allowed.contains(
            geo.LineString(xy[2:-2])
        ):
            raise ValueError("Invalid inset")
        geo.prepare(track.allowed)
        k = np.gradient(np.unwrap(np.arctan2(tangent[:, 1], tangent[:, 0])), s)
        if (s[k.argmax()], s[k.argmin()]) != GATES[2:4] or np.mean(
            k[(s > 1300) & (s < 1700)]
        ) >= -0.002:
            raise ValueError("Unexpected turn sequence")
        self.track = track
        self.road = track.allowed
        pts = np.asarray(self.road.exterior.coords)
        self.tree = geo.STRtree(geo.linestrings(np.stack([pts[:-1], pts[1:]], axis=1)))
        # Translate the optimizer's knot window to T4, leaving physical distances intact.
        shift = GATES[2] - 930.0
        proxy = SimpleNamespace(
            stations=s - shift, center=lambda u, *args: center(u + shift, *args)
        )
        path = plan(proxy)
        table = np.column_stack([path, xy, tangent, track.left, track.right, np.zeros(len(s))])
        # M3 at() indexes from lap station 430 m. Padding is never driven.
        self.table = np.pad(table, ((int(2 * (s[0] - 430)), 0), (0, 0)), mode="edge")
        self.gates = np.array(GATES)
        self.p = parameters(Vehicle())
        self.initial = np.array(
            [
                *center(ENTRY),
                np.arctan2(*center(ENTRY, 1)[::-1]),
                72.0,
                0.0,
                ENTRY,
                0.0,
                0.0,
                0.0,
                1.0,
            ]
        )
