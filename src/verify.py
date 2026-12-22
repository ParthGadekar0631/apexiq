"""Replay all published warehouse partitions twice in a disposable schema."""

import json
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from psycopg import sql

from src.warehouse import connect, load, migrate, read_snapshot


def fingerprint(db):
    evidence = {}
    for table in [
        "dim_race",
        "dim_entry",
        "fact_result",
        "fact_stop",
        "fact_lap",
        "fact_stint",
        "race_control",
        "weather",
        "v_overview",
        "v_pit",
        "v_scorecard",
    ]:
        omit = " - 'loaded_at'" if table == "dim_race" else ""
        rows = db.execute(f"select (to_jsonb(t){omit})::text from {table} t").fetchall()
        evidence[table] = {
            "rows": len(rows),
            "sha256": sha256("\n".join(sorted(row[0] for row in rows)).encode()).hexdigest(),
        }
    return evidence


def main():
    with connect() as db, db.transaction(force_rollback=True):
        races = db.execute("select session_key,run_id from dim_race order by round_no").fetchall()
        if not races:
            raise ValueError("Load a race first")
        reference = fingerprint(db)
        schema = sql.Identifier("replay_" + uuid4().hex)
        db.execute(sql.SQL("create schema {}").format(schema))
        db.execute(sql.SQL("set local search_path to {}").format(schema))
        migrate(db)
        for i in range(2):
            for key, run in races:
                data, digest = read_snapshot(Path("data/raw") / run / str(key))
                state = load(db, data, key, run, digest)
                if i and state != "unchanged":
                    raise RuntimeError(f"{key} reinserted")
            actual = fingerprint(db)
            if reference != actual:
                raise ValueError([t for t in reference if reference[t] != actual[t]])
        report = {
            "test": "T01",
            "requirement": "FR01",
            "tester": "src.verify",
            "timestamp": datetime.now(UTC).isoformat(),
            "sessions": races,
            "expected": "Production = clean rebuild = replay excluding loaded_at",
            "actual": reference,
            "status": "PASS",
        }
    Path("docs/testing").mkdir(exist_ok=True, parents=True)
    Path("docs/testing/replay.json").write_text(json.dumps(report, indent=2) + "\n")
    print("PASS", len(races), "sessions rebuilt and replayed")


if __name__ == "__main__":
    main()
