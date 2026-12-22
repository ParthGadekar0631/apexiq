"""FR05. Rebuild the reviewed Suzuka case from a single database snapshot."""

import itertools
import json
import math
import re
from datetime import timedelta
from pathlib import Path

from psycopg.rows import dict_row
from scipy.stats import linregress

from src.warehouse import connect

ENTRY = 10006081
PIT_LOSS = 20.0  # Scenario assumption in seconds. Independent of lane time.
WINDOW = range(16, 26)
P = 20


def check_context(weather, messages, start, end):
    if (
        not weather
        or weather[0]["date"] > start
        or weather[-1]["date"] < end
        or any(s["rainfall"] != 0 for s in weather)
        or any(
            (b["date"] - a["date"]).total_seconds() > 120 for a, b in itertools.pairwise(weather)
        )
    ):
        raise ValueError("Wet or incomplete weather coverage")
    if any(m["date"] is None or not m["message"] for m in messages):
        raise ValueError("Incomplete race control context")
    if not (
        any(m["flag"] == "GREEN" and m["date"] <= start for m in messages)
        and any(
            m["flag"] == "CHEQUERED" and m["date"] >= end - timedelta(minutes=2) for m in messages
        )
    ):
        raise ValueError("No green or finish evidence")
    for m in messages:
        # Reject the whole case on disruption, avoiding uncertain restart boundaries.
        if m["flag"] not in (None, "GREEN", "BLUE", "CHEQUERED") or re.search(
            r"SAFETY CAR|\bV?SC\b|\bRED FLAG|YELLOW|SUSPEND|\b81\b", m["message"] or ""
        ):
            raise ValueError(f"Review control message before fitting: {m['message']}")


def prepare(laps, stints, stops, weather, messages):
    if (
        len(stints) != 2
        or len(stops) != 1
        or stops[0]["lap_number"] != P
        or [(s["compound"], s["lap_start"], s["lap_end"]) for s in stints]
        != [("MEDIUM", 1, P), ("HARD", P + 1, 53)]
        or any(s["tyre_age_at_start"] is None or s["tyre_age_at_start"] < 0 for s in stints)
    ):
        raise ValueError("Unverified stop, compound or stint boundary")
    if (
        [r["lap_number"] for r in laps] != list(range(1, 54))
        or [r["lap_number"] for r in laps if r["is_pit_out_lap"]] != [P + 1]
        or any(r["date_start"] is None or r["is_pit_out_lap"] is None for r in laps)
    ):
        raise ValueError("Incomplete timing or unverified out-lap")
    check_context(
        weather,
        messages,
        laps[0]["date_start"],
        laps[-1]["date_start"] + timedelta(seconds=float(laps[-1]["lap_duration"] or 0)),
    )
    samples = []
    for row in laps:
        lap = row["lap_number"]
        stint = stints[int(lap > P)]
        if row["assignment"] != "matched" or row["stint_number"] != stint["stint_number"]:
            raise ValueError(f"Ambiguous lap {lap}")
        seconds = float(row["lap_duration"] or 0)
        reason = {1: "standing start", P: "in-lap", P + 1: "out-lap"}.get(lap)
        if seconds <= 0 or not math.isfinite(seconds):
            reason = "missing or invalid duration"
            if lap in WINDOW:
                raise ValueError(f"Incomplete observed window at lap {lap}")
            seconds = None
        samples.append(
            {
                "lap": lap,
                "compound": stint["compound"],
                "seconds": seconds,
                "age": stint["tyre_age_at_start"] + lap - stint["lap_start"] + 1,
                "excluded": reason,
            }
        )
    return samples


def fit(samples, compound):
    clean = [r for r in samples if r["compound"] == compound and not r["excluded"]]
    ages = [r["age"] for r in clean]
    if len(clean) < 5 or len(set(ages)) < 2:
        raise ValueError(f"Insufficient clean {compound} laps or age variation")
    result = linregress(ages, [r["seconds"] for r in clean])
    return {
        "n": len(clean),
        "slope": float(result.slope),
        "intercept": float(result.intercept),
        "min_age": min(ages),
        "max_age": max(ages),
        "r_squared": float(result.rvalue**2) if math.isfinite(result.rvalue) else None,
    }


def compare(samples, alt=P - 2):
    if type(alt) is not int or not WINDOW.start < alt <= P:
        raise ValueError("Select a supported stop lap from 17 to 20")
    models = {c: fit(samples, c) for c in ("MEDIUM", "HARD")}
    window = [r for r in samples if r["lap"] in WINDOW]
    if [r["lap"] for r in window] != list(WINDOW) or any(r["seconds"] is None for r in window):
        raise ValueError("Incomplete observed window")
    first_hard = next(r["age"] for r in window if r["lap"] == P + 1)
    schedule = []
    warnings = []
    for row in window:
        lap = row["lap"]

        def predict(stop, row=row, lap=lap):
            tyre, age = (
                (row["compound"], row["age"])
                if lap <= stop
                else ("HARD", first_hard + lap - stop - 1)
            )
            model = models[tyre]
            if not model["min_age"] <= age <= model["max_age"]:
                warnings.append(f"{tyre} age {age}")
            return {"compound": tyre, "age": age, "pace": model["intercept"] + model["slope"] * age}

        schedule.append({"lap": lap, "base": predict(P), "alt": predict(alt)})
    observed = math.fsum(r["seconds"] for r in window)
    baseline = PIT_LOSS + math.fsum(r["base"]["pace"] for r in schedule)
    alternative = PIT_LOSS + math.fsum(r["alt"]["pace"] for r in schedule)
    delta = baseline - alternative
    affected = sum(r["base"] != r["alt"] for r in schedule)
    spread = 0.2 * affected
    result = {
        "entry_id": ENTRY,
        "actual_lap": P,
        "alternative_lap": alt,
        "compound_a": "MEDIUM",
        "compound_b": "HARD",
        "n_a": models["MEDIUM"]["n"],
        "n_b": models["HARD"]["n"],
        "observed": observed,
        "baseline": baseline,
        "alternative": alternative,
        "delta": delta,
        "error_s": baseline - observed,
        "low_s": delta - spread,
        "high_s": delta + spread,
        "warning": "Extrapolation: " + ", ".join(dict.fromkeys(warnings)) if warnings else None,
        "status": "Available",
        "window_start": WINDOW.start,
        "window_end": WINDOW.stop - 1,
    }
    return result, {
        "models": models,
        "affected": affected,
        "schedule": schedule,
        "sign_reverses": delta - spread < 0 < delta + spread,
    }


def main():
    with connect() as db, db.cursor(row_factory=dict_row) as cur:
        cur.execute("set transaction isolation level repeatable read")
        case = cur.execute(
            """select session_key,run_id,full_name from dim_entry
                            join dim_race using(session_key) where entry_id=%s""",
            (ENTRY,),
        ).fetchone()
        if not case:
            raise SystemExit("Unavailable. Load Suzuka 10006 first.")
        laps = cur.execute(
            "select * from fact_lap where entry_id=%s order by lap_number", (ENTRY,)
        ).fetchall()
        stints = cur.execute(
            "select * from fact_stint where entry_id=%s order by stint_number", (ENTRY,)
        ).fetchall()
        stops = cur.execute(
            "select lap_number from fact_stop where entry_id=%s", (ENTRY,)
        ).fetchall()
        weather = cur.execute(
            "select date,rainfall from weather where session_key=10006 order by date"
        ).fetchall()
        messages = cur.execute(
            "select date,message,flag from race_control where session_key=10006"
        ).fetchall()
        cur.execute("delete from scenarios where entry_id=%s", (ENTRY,))
        audit = dict(
            **case, pit_loss=PIT_LOSS, weather_samples=len(weather), control_messages=len(messages)
        )
        try:
            audit["laps"] = prepare(laps, stints, stops, weather, messages)
            comparisons = [compare(audit["laps"], p) for p in (P - 2, P - 1, P - 3, P)]
            audit["comparisons"] = [dict(**result, **trace) for result, trace in comparisons]
            for result, _ in comparisons:
                cur.execute(
                    f"insert into scenarios ({','.join(result)}) values ({','.join(['%s'] * len(result))})",
                    tuple(result.values()),
                )
                print(result)
        except ValueError as error:
            audit["unavailable"] = str(error)
    out = Path("reports/analysis/strategy.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    if "unavailable" in audit:
        raise SystemExit("Unavailable. " + audit["unavailable"])


if __name__ == "__main__":
    main()
