"""Immutable per-driver Monza Race snapshots, independent of the V1 warehouse."""

import argparse
import hashlib
import json
import sqlite3
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "monza"
V1_RUN = "20261222T041430Z-73902bcf"
DRIVERS = {1: "VER", 4: "NOR", 81: "PIA"}
FEEDS = ("car_data", "location", "intervals")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, expected):
    data = path.read_bytes()
    if sha(data) != expected:
        raise ValueError(f"Checksum mismatch: {path.name}")
    return json.loads(data)


def context(v1):
    manifest = ROOT.parent / "reports/analysis/manifest.jsonl"
    records = [json.loads(line) for line in manifest.read_text().splitlines()]
    folder = v1 / "data/raw" / V1_RUN / "9912"
    result = {}
    for name in ("drivers", "laps", "pit", "stints", "race_control", "weather", "session_result"):
        (record,) = [
            r
            for r in records
            if r["endpoint"] == name
            and r["params"] == {"session_key": 9912}
            and r["run_id"] == V1_RUN
            and r["validation"] == "passed"
        ]
        result[name] = checked(folder / f"{name}.json", record["sha256"])
    return result


def throttle(delay=0):
    # Reserve starts at least 2.1 seconds apart across Lab processes.
    with sqlite3.connect(DATA / "quota.sqlite", timeout=90) as db:
        db.execute("create table if not exists quota (id integer primary key, due real)")
        db.execute("begin immediate")
        due = db.execute("select coalesce(max(due),0) from quota").fetchone()[0]
        if delay:
            due = max(due, time.time() + delay)
        else:
            time.sleep(max(0, due - time.time()))
            due = time.time() + 2.1
        db.execute("insert or replace into quota values(1,?)", (due,))


def retry_delay(value, attempt):
    if not value:
        return 2**attempt
    if value.isdigit():
        return max(1, int(value))
    return max(1, parsedate_to_datetime(value).timestamp() - time.time())


def fetch(folder, driver, feed):
    params = {"session_key": 9912, "driver_number": driver}
    for attempt in range(1, 4):
        throttle()
        record = {
            "endpoint": feed,
            "params": params,
            "attempt": attempt,
            "run_id": folder.name,
            "fetched_at": datetime.now(UTC).isoformat(),
            "http_status": None,
            "sha256": None,
            "validation": "failed",
            "failure": None,
            "rows": None,
        }
        retry = None
        try:
            response = requests.get(
                f"https://api.openf1.org/v1/{feed}", params=params, timeout=(10, 60)
            )
            raw = response.content
            path = folder / f"{feed}-{attempt}.json"
            with path.open("xb") as stream:
                stream.write(raw)
            record.update(http_status=response.status_code, sha256=sha(raw), file=path.name)
            if response.status_code in (408, 429, 500, 502, 503, 504):
                retry = retry_delay(response.headers.get("Retry-After"), attempt)
            response.raise_for_status()
            rows = json.loads(raw)
            if (
                not isinstance(rows, list)
                or not rows
                or any(
                    not isinstance(r, dict)
                    or not r.get("date")
                    or any(r.get(k) != v for k, v in params.items())
                    for r in rows
                )
            ):
                raise ValueError("Empty feed, missing time or unexpected identity")
            record.update(validation="passed", rows=len(rows))
        except (requests.Timeout, requests.ConnectionError) as exc:
            retry = 2**attempt
            record["failure"] = type(exc).__name__
        except (requests.RequestException, ValueError) as exc:
            record["failure"] = str(exc)
        finally:
            with (folder / "manifest.jsonl").open("a", encoding="utf8") as stream:
                stream.write(json.dumps(record) + "\n")
        if record["validation"] == "passed":
            return record
        if retry:
            throttle(retry)
        if not retry or retry > 60:
            break
    raise RuntimeError(record)


def load(folder, driver):
    records = json.loads((folder / "ready.json").read_bytes())
    if set(records) != set(FEEDS):
        raise ValueError("Incomplete snapshot")
    tables = {}
    for name, r in records.items():
        if (
            r["params"] != {"session_key": 9912, "driver_number": driver}
            or r["endpoint"] != name
            or r["validation"] != "passed"
        ):
            raise ValueError("Wrong snapshot")
        tables[name] = checked(folder / r["file"], r["sha256"])
    return tables


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("drivers", type=int, choices=DRIVERS, nargs="+")
    for driver in parser.parse_args().drivers:
        folder = DATA / (datetime.now(UTC).strftime("%Y%m%dT%H%M%S.%fZ") + f"-{driver}")
        folder.mkdir(parents=True)
        print(folder.name, flush=True)
        records = {name: fetch(folder, driver, name) for name in FEEDS}
        temp = folder / "ready.tmp"
        temp.write_text(json.dumps(records, indent=2))
        temp.replace(folder / "ready.json")
        print({k: v["rows"] for k, v in records.items()})
