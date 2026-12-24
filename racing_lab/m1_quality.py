"""Monza 9912 only. Keep each driver's streams separate and audit every lap."""

import itertools
import math
import re
from bisect import bisect_left
from datetime import datetime

import numpy as np

from .m1_source import DRIVERS

LENGTH = 5793
WINDOW = range(5, 31)


def utc(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError("Missing UTC offset")
    return stamp.timestamp()


class Stream:
    def __init__(self, rows):
        unique = {}
        for r in rows:
            t = utc(r["date"])
            if t in unique and unique[t] != r:
                raise ValueError("Conflicting telemetry timestamp")
            unique[t] = r
        self.times = sorted(unique)
        self.rows = [unique[t] for t in self.times]
        self.duplicates = len(rows) - len(self.rows)

    def window(self, a, b, bracket=False):
        lo, hi = bisect_left(self.times, a), bisect_left(self.times, b)
        if bracket and (lo == 0 or hi == len(self.times)):
            raise ValueError("coverage")
        return self.rows[lo - int(bracket) : hi + int(bracket)]


def conditions(ctx, driver, n, a, b):
    reasons = []
    stints = [
        r
        for r in ctx["stints"]
        if r["driver_number"] == driver and r["lap_start"] <= n <= r["lap_end"]
    ]
    if len(stints) != 1:
        reasons.append("ambiguous_stint")
    elif (stints[0]["compound"], stints[0]["lap_start"], stints[0]["tyre_age_at_start"]) != (
        "MEDIUM",
        1,
        0,
    ):
        reasons.append("tyres")
    for r in ctx["pit"]:
        if r["driver_number"] == driver and n in (r["lap_number"], r["lap_number"] + 1):
            reasons.append("pit")
    weather = [
        (utc(r["date"]), r["rainfall"])
        for r in ctx["weather"]
        if a - 65 <= utc(r["date"]) <= b + 65
    ]
    if (
        not weather
        or min(t for t, _ in weather) > a
        or max(t for t, _ in weather) < b
        or max(np.diff(sorted(t for t, _ in weather)), default=999) > 65
    ):
        reasons.append("weather_unknown")
    if any(v != 0 for _, v in weather):
        reasons.append("wet_or_unknown")
    active = set()
    started = False
    for r in sorted(ctx["race_control"], key=lambda r: r["date"]):
        msg = r["message"]
        deletion = re.search(r"CAR (\d+) .*DELETED .*LAP (\d+)", msg)
        if deletion and tuple(map(int, deletion.groups())) == (driver, n):
            reasons.append("deleted")
        t = utc(r["date"])
        if t >= b:
            continue
        if msg == "SESSION STARTED" and t <= a:
            started = True
        if t >= a and active:
            reasons.append("caution")
        if r["flag"] in ("YELLOW", "DOUBLE YELLOW", "RED") or "SAFETY CAR" in msg:
            active.add(r["sector"])
        elif r["flag"] in ("CLEAR", "GREEN"):
            active.discard(r["sector"])
    if active or not started:
        reasons.append("caution" if active else "control_unknown")
    return reasons


def traffic(ctx, intervals, d, n, a, onset):
    # The leader has only a zero/null update at the timing line. Confirm order independently.
    other = [
        (utc(r["date_start"]), r["lap_number"])
        for r in ctx["laps"]
        if r["driver_number"] != d and r["date_start"]
    ]
    ahead = [round(a - t, 3) for t, _ in other if 0 <= a - t <= 4]
    leader = not any(t <= a and lap == n for t, lap in other)
    if leader:
        rows = intervals.window(a - 1, a + 1)
        if any(r["interval"] in (None, 0) and r["gap_to_leader"] in (None, 0) for r in rows):
            return "leader", min(ahead, default=None), None
    rows = intervals.window(onset - 3, onset + 3)
    if not rows or any(
        not isinstance(r["interval"], (float, int)) or r["interval"] <= 0 for r in rows
    ):
        return "unknown", None, None
    sample = min(rows, key=lambda r: r["interval"])
    return (
        "timed",
        round(min([sample["interval"], *ahead]), 3),
        round(utc(sample["date"]) - onset, 3),
    )


def eligible(row, cut=2):
    return (
        not row["reasons"]
        and row["traffic"] != "unknown"
        and (row["gap_s"] is None or row["gap_s"] >= cut)
    )


def measure(ctx, streams, row, a, b, s1):
    car = streams["car_data"].window(a, b, True)
    loc = streams["location"].window(a, a + s1, True)
    times = np.array([utc(r["date"]) - a for r in car])
    lt = np.array([utc(r["date"]) - a for r in loc])
    row.update(car_gap_s=round(max(np.diff(times)), 3), location_gap_s=round(max(np.diff(lt)), 3))
    reasons = row["reasons"]
    if row["car_gap_s"] > 1:
        reasons.append("car_gap")
    if row["location_gap_s"] > 1:
        reasons.append("location_gap")
    if any(
        not all(isinstance(r[k], (int, float)) and math.isfinite(r[k]) for k in ("x", "y", "z"))
        or (r["x"] == r["y"] == 0)
        for r in loc
    ):
        reasons.append("location_invalid")
    if any(not isinstance(r["speed"], (int, float)) or not 0 < r["speed"] <= 400 for r in car):
        raise ValueError("speed_invalid")
    mask = (times >= 0) & (times < s1)
    samples = [r for r, inside in zip(car, mask, strict=True) if inside]
    if any(
        r["brake"] not in (0, 100)
        or r["n_gear"] not in range(1, 9)
        or r["throttle"] not in range(101)
        for r in samples
    ):
        raise ValueError("controls_invalid")
    row["drs"] = any(r["drs"] in (10, 12, 14) for r in samples)
    if any(r["drs"] not in (0, 1, 8, 10, 12, 14) for r in samples):
        reasons.append("drs_unknown")
    if not samples:
        raise ValueError("coverage")
    t = times[mask]
    row["max_loc_skew_s"] = round(max(np.min(abs(lt - x)) for x in t), 3)
    brake = np.array([r["brake"] for r in samples])
    changes = np.where(np.diff(brake) == 100)[0]
    if not len(changes) or not 4 < t[changes[0] + 1] < 12 or brake[0]:
        raise ValueError("onset_unknown")
    i = int(changes[0])
    onset = a + t[i + 1]
    flag, gap, age = traffic(ctx, streams["intervals"], row["car"], row["lap"], a, onset)
    row.update(traffic=flag, gap_s=gap, interval_offset_s=age)
    if "car_gap" in reasons:
        return None
    grid = np.unique(np.r_[0, times[1:-1], s1, b - a])
    speed = np.interp(grid, times, [r["speed"] for r in car])
    distance = np.r_[0, np.cumsum(np.diff(grid) * (speed[1:] + speed[:-1]) / 7.2)]
    sector = float(distance[np.searchsorted(grid, s1)])
    row.update(
        raw_lap_m=round(distance[-1], 3),
        raw_s1_m=round(sector, 3),
        residual_m=round(distance[-1] - LENGTH, 3),
    )
    if abs(row["residual_m"]) > 0.02 * LENGTH:
        reasons.append("distance")
    return {
        "t": t,
        "raw_m": np.interp(t, grid, distance),
        "sector": sector,
        "lap": distance[-1],
        "samples": samples,
        "index": i,
    }


def screen(ctx, tables, d):
    streams = {k: Stream(v) for k, v in tables.items()}
    if not any(r["driver_number"] == d and r["dns"] is False for r in ctx["session_result"]):
        raise ValueError("Unconfirmed start")
    laps = [r for r in ctx["laps"] if r["driver_number"] == d]
    by_id = {r["lap_number"]: r for r in laps}
    if len(by_id) != len(laps):
        raise ValueError("Duplicate lap")
    starts = [(n, utc(r["date_start"])) for n, r in sorted(by_id.items()) if r["date_start"]]
    if any(left >= right for (_, left), (_, right) in itertools.pairwise(starts)):
        raise ValueError("Nonmonotone lap windows")
    rows = []
    traces = {}
    for n, r in sorted(by_id.items()):
        reasons = []
        row = {
            "car": d,
            "driver": DRIVERS[d],
            "lap": n,
            "reasons": reasons,
            "traffic": "unknown",
            "gap_s": None,
        }
        rows.append(row)
        if n not in WINDOW:
            reasons.append("lap_one" if n == 1 else "outside_window")
        if r["is_pit_out_lap"] is not False:
            reasons.append("pit_out_or_unknown")
        next_start = by_id.get(n + 1, {}).get("date_start")
        if not all([next_start, r["date_start"], r["lap_duration"], r["duration_sector_1"]]):
            reasons.append("timing")
            continue
        a, b = utc(r["date_start"]), utc(next_start)
        row["clock_delta_s"] = round(b - a - r["lap_duration"], 3)
        if not 0 < r["duration_sector_1"] < b - a or abs(row["clock_delta_s"]) > 0.25:
            reasons.append("boundary")
            continue
        reasons.extend(conditions(ctx, d, n, a, b))
        if n in WINDOW:
            try:
                trace = measure(ctx, streams, row, a, b, r["duration_sector_1"])
                if trace:
                    traces[n] = trace
            except ValueError as exc:
                reasons.append(str(exc))
    return rows, traces, {k: v.duplicates for k, v in streams.items()}
