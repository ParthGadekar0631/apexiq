"""Offline, checksum-verified replay. One transaction per session."""

import argparse
import json
import os
from collections import defaultdict
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

import psycopg
from dotenv import load_dotenv

from src.ingestion import FIELDS, KEYS, validate


def connect():
    load_dotenv(".env")
    if os.getenv("DATABASE_URL"):
        return psycopg.connect(os.environ["DATABASE_URL"], options="-c timezone=UTC")
    return psycopg.connect(
        host="127.0.0.1",
        port=os.getenv("APEX_PORT", "15482"),
        dbname="apexiq",
        user="apex",
        password=os.environ["POSTGRES_PASSWORD"],
        options="-c timezone=UTC",
    )


def migrate(db):
    for name in ("schema", "views"):
        path = Path(f"sql/{name}.sql")
        if path.exists():
            db.execute(path.read_text(encoding="utf-8"))


def read_snapshot(folder):
    key = int(folder.name)
    run = folder.parent.name
    if not (folder / "ready").exists():
        raise ValueError("Unvalidated snapshot")
    manifest = folder.parents[2] / "manifests" / (run + ".jsonl")
    checks = {
        (m["endpoint"], m["params"].get("session_key")): m["sha256"]
        for m in map(json.loads, manifest.read_text().splitlines())
        if m["validation"] == "passed" and "endpoint" in m
    }
    data = {}
    digest = sha256()
    for endpoint in FIELDS:
        sessions = endpoint == "sessions"
        raw = ((folder.parent if sessions else folder) / (endpoint + ".json")).read_bytes()
        if sha256(raw).hexdigest() != checks[endpoint, None if sessions else key]:
            raise ValueError(f"Checksum mismatch {endpoint}")
        rows = json.loads(raw)
        validate(endpoint, rows, key)
        if endpoint in KEYS:
            fields = FIELDS[endpoint].split()[: KEYS[endpoint]]
            rows = list({tuple(row[f] for f in fields): row for row in rows}.values())
        data[endpoint] = rows
        digest.update(raw)
    return data, digest.hexdigest()


def transform(data, key):
    calendar = sorted(data["sessions"], key=lambda row: row["date_start"])
    round_no, race = next((i, r) for i, r in enumerate(calendar, 1) if r["session_key"] == key)
    stints = defaultdict(list)
    drivers = {r["driver_number"] for r in data["drivers"]}
    if drivers != {r["driver_number"] for r in data["session_result"]}:
        raise ValueError("Incomplete results")
    for r in data["stints"]:
        stints[r["driver_number"]].append(r)
    tables = {}
    for feed, table in zip(
        ("drivers", "session_result", "pit", "stints", "laps", "race_control", "weather"),
        (
            "dim_entry",
            "fact_result",
            "fact_stop",
            "fact_stint",
            "fact_lap",
            "race_control",
            "weather",
        ),
        strict=True,
    ):
        output = []
        for idx, row in enumerate(data[feed], 1):
            base = {f: row[f] for f in FIELDS[feed].split()}
            for field in ("date", "date_start"):
                if base.get(field):
                    stamp = datetime.fromisoformat(base[field])
                    if not stamp.tzinfo:
                        raise ValueError("Timestamp without zone")
                    base[field] = stamp.astimezone(UTC)
            if "driver_number" in base:
                driver = row["driver_number"]
                if driver not in drivers or row["session_key"] != key:
                    raise ValueError(f"Unresolved {feed} {driver}")
                if feed != "drivers":
                    del base["driver_number"], base["session_key"]
                base["entry_id"] = key * 1000 + driver
            if feed == "laps":
                matches = [
                    s["stint_number"]
                    for s in stints[driver]
                    if s["lap_start"] is not None
                    and s["lap_end"] is not None
                    and s["lap_start"] <= row["lap_number"] <= s["lap_end"]
                ]
                base.update(
                    stint_number=matches[0] if len(matches) == 1 else None,
                    assignment="matched"
                    if len(matches) == 1
                    else "overlap"
                    if matches
                    else "unmatched",
                )
            if feed == "race_control":
                base["source_row"] = idx
            if feed == "pit":
                base["exception_reason"] = None
                if (
                    key == 10006
                    and driver in (1, 4)
                    and row["lap_number"] == 21
                    and any(
                        "PIT EXIT INCIDENT INVOLVING CARS 1 (VER) AND 4 (NOR)"
                        in (m["message"] or "")
                        for m in data["race_control"]
                    )
                ):
                    base["exception_reason"] = (
                        "Pit exit review (control laps 25–26). No duration attribution."
                    )
            output.append(base)
        tables[table] = output
    return round_no, race, tables


def load(db, data, key, run, digest):
    with db.transaction():
        db.execute("select pg_advisory_xact_lock(%s)", (key,))
        if db.execute(
            "select 1 from dim_race where session_key=%s and digest=%s", (key, digest)
        ).fetchone():
            db.execute(
                "update dim_race set run_id=%s, loaded_at=now() where session_key=%s and run_id<>%s",
                (run, key, run),
            )
            return "unchanged"
        rnd, race, tables = transform(data, key)
        db.execute("delete from dim_race where session_key=%s", (key,))
        db.execute(
            """insert into dim_race(session_key,meeting_key,round_no,location,date_start,year,session_name,run_id,digest)
                     values (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                key,
                race["meeting_key"],
                rnd,
                race["location"],
                race["date_start"],
                race["year"],
                race["session_name"],
                run,
                digest,
            ),
        )
        for table, rows in tables.items():
            if not rows:
                raise ValueError(f"Missing {table}")
            with db.cursor().copy(f"copy {table} ({','.join(rows[0])}) from stdin") as stream:
                for row in rows:
                    stream.write_row(tuple(row.values()))
        return {name: len(rows) for name, rows in tables.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", help="migrate, latest or a run ID")
    args = parser.parse_args()
    with connect() as db:
        db.autocommit = True
        with db.transaction():
            migrate(db)
        if args.run == "migrate":
            return
        root = Path("data/raw")
        base = max(root.iterdir()) if args.run == "latest" else root / args.run
        folders = sorted(p for p in base.iterdir() if p.name.isdigit())
        errors = []
        for folder in folders:
            try:
                data, digest = read_snapshot(folder)
                print(folder.name, load(db, data, int(folder.name), base.name, digest))
            except (OSError, ValueError, KeyError, TypeError, StopIteration, psycopg.Error) as exc:
                reject = Path("data/quarantine") / base.name
                reject.mkdir(parents=True, exist_ok=True)
                (reject / (folder.name + ".json")).write_text(
                    json.dumps({"source": str(folder), "reason": str(exc)})
                )
                errors.append((folder.name, str(exc)))
        if errors or not folders:
            raise SystemExit(f"Check coverage and quarantine {errors}")


if __name__ == "__main__":
    main()
