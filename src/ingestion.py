"""OpenF1 2025 immutable snapshots. Run one process at a time per IP."""

import argparse
import json
import logging
import math
import time
from collections import deque
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import requests

LOGGER = logging.getLogger(__name__)
API = "https://api.openf1.org/v1/"
FIELDS = {
    "sessions": "session_key meeting_key location date_start year session_name",
    "drivers": "session_key driver_number full_name team_name",
    "session_result": "session_key driver_number position dnf dns dsq number_of_laps",
    "pit": "session_key driver_number date lap_number stop_duration lane_duration",
    "laps": "session_key driver_number lap_number lap_duration date_start is_pit_out_lap",
    "stints": "session_key driver_number stint_number compound lap_start lap_end tyre_age_at_start",
    "race_control": "session_key date category flag message lap_number",
    "weather": "session_key date rainfall track_temperature",
}
KEYS = {
    "sessions": 1,
    "drivers": 2,
    "session_result": 2,
    "pit": 3,
    "laps": 3,
    "stints": 3,
    "weather": 2,
}
RETRY = {408, 429, 500, 502, 503, 504}
TYPES = {
    **dict.fromkeys(
        [
            "session_key",
            "meeting_key",
            "year",
            "driver_number",
            "position",
            "number_of_laps",
            "lap_number",
            "stint_number",
            "lap_start",
            "lap_end",
            "tyre_age_at_start",
        ],
        (int,),
    ),
    **dict.fromkeys(["dnf", "dns", "dsq", "is_pit_out_lap"], (bool,)),
    **dict.fromkeys(
        ["lane_duration", "stop_duration", "lap_duration", "rainfall", "track_temperature"],
        (int, float),
    ),
}


def now():
    return datetime.now(UTC)


def retry_after(value):
    """Honor delta-seconds or an HTTP date, including malformed responses."""
    if value is None:
        return 61
    if value.isdigit():
        return max(61, int(value))
    try:
        return max(61, (parsedate_to_datetime(value) - now()).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return 61


def key_value(field, value):
    if field in {"date", "date_start"} and value is not None:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            raise ValueError("Timestamp lacks a timezone")
        return parsed.astimezone(UTC)
    return value


def validate(endpoint, rows, key):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Empty or invalid required feed")
    fields = FIELDS[endpoint].split()
    required = set(fields)
    seen = {}
    duplicates = 0
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or not row.keys() >= required:
            raise ValueError(f"{endpoint}[{i}] missing required fields")
        for field in fields:
            value = row[field]
            if value is None:
                continue
            if type(value) not in TYPES.get(field, (str,)) or (
                isinstance(value, float) and not math.isfinite(value)
            ):
                raise ValueError(f"{endpoint}[{i}] invalid {field}")
            if field == "date_start" or (field == "date" and endpoint == "race_control"):
                key_value(field, value)
        if endpoint == "sessions":
            if (
                row["year"] != 2025
                or row["session_name"] != "Race"
                or type(row["session_key"]) is not int
            ):
                raise ValueError("Invalid session scope")
        elif row["session_key"] != key:
            raise ValueError("Wrong session")
        if endpoint in KEYS:
            identity = tuple(key_value(f, row[f]) for f in fields[: KEYS[endpoint]])
            if None in identity:
                raise ValueError(f"Null business key at row {i}")
            if identity in seen:
                if row != seen[identity]:
                    raise ValueError(f"Conflicting key {identity} at row {i}")
                duplicates += 1
            seen[identity] = row
    return duplicates


class Client:
    def __init__(self, root=Path("data"), resume=None):
        if resume and (
            Path(resume).name != resume or not (root / "manifests" / (resume + ".jsonl")).is_file()
        ):
            raise ValueError("Unknown run")
        self.run_id = resume or now().strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
        self.base = root / "raw" / self.run_id
        self.base.mkdir(parents=True, exist_ok=bool(resume))
        self.manifest = root / "manifests" / (self.run_id + ".jsonl")
        self.manifest.parent.mkdir(parents=True, exist_ok=True)
        self.quarantine = root / "quarantine" / self.run_id
        self.http = requests.Session()
        self.metadata = {}
        if resume:
            for row in map(json.loads, self.manifest.read_text().splitlines()):
                if row["validation"] == "passed":
                    self.metadata[row["params"].get("session_key"), row["endpoint"]] = row
        self.history = deque(maxlen=28)
        # Carry rolling limits across sequential CLI runs (pilot followed by season).
        started, current = now(), time.monotonic()
        for path in sorted(self.manifest.parent.glob("*.jsonl")):
            if path.stat().st_mtime < started.timestamp() - 61:
                continue
            for line in path.read_text(encoding="utf-8").splitlines():
                event = json.loads(line)
                age = (started - datetime.fromisoformat(event["fetched_at"])).total_seconds()
                if 0 <= age < 61:
                    self.history.append(current - age)
        LOGGER.info("OpenF1 run %s", self.run_id)

    def pace(self):
        if self.history:
            due = self.history[-1] + 0.42
            if len(self.history) == self.history.maxlen:
                due = max(due, self.history[0] + 61)
            time.sleep(max(0, due - time.monotonic()))
        self.history.append(time.monotonic())

    def log(self, event):
        with self.manifest.open("a", encoding="utf-8") as out:
            print(json.dumps(event), file=out)

    def reject(self, event):
        """Keep bad bytes in their run and write a quarantine pointer to the offending feed."""
        key = event["params"].get("session_key")
        folder = self.base / str(key) if key else self.base
        source = folder / (event["endpoint"] + ".json")
        self.quarantine.mkdir(parents=True, exist_ok=True)
        with (self.quarantine / "ingestion.jsonl").open("a", encoding="utf-8") as out:
            print(
                json.dumps({**event, "source": str(source) if source.exists() else None}), file=out
            )

    def fetch(self, endpoint, key=None):
        folder = self.base / str(key) if key else self.base
        if (key, endpoint) in self.metadata:
            raw = (folder / (endpoint + ".json")).read_bytes()
            if sha256(raw).hexdigest() != self.metadata[key, endpoint]["sha256"]:
                raise ValueError("Resume checksum mismatch")
            rows = json.loads(raw)
            validate(endpoint, rows, key)
            return rows
        folder.mkdir(exist_ok=True)
        params = {"session_key": key} if key else {"year": 2025, "session_name": "Race"}
        for attempt in range(1, 5):
            self.pace()
            event = {
                "run_id": self.run_id,
                "endpoint": endpoint,
                "params": params,
                "attempt": attempt,
                "fetched_at": now().isoformat(),
                "http_status": None,
                "record_count": None,
                "sha256": None,
                "validation": "failed",
                "failure_reason": None,
            }
            delay = 2**attempt
            try:
                response = self.http.get(API + endpoint, params=params, timeout=(8, 40))
                event.update(
                    http_status=response.status_code,
                    fetched_at=now().isoformat(),
                    sha256=sha256(response.content).hexdigest(),
                )
                if response.status_code == 429:
                    delay = retry_after(response.headers.get("Retry-After"))
                response.raise_for_status()
                with (folder / (endpoint + ".json")).open("xb") as out:
                    out.write(response.content)
                rows = response.json()
                event["record_count"] = len(rows) if isinstance(rows, list) else None
                event["exact_duplicates"] = validate(endpoint, rows, key)
                event["validation"] = "passed"
                self.metadata[(key, endpoint)] = event
                return rows
            except (requests.RequestException, ValueError, TypeError, OSError) as exc:
                event["failure_reason"] = str(exc)
                LOGGER.warning("%s %s attempt %d: %s", key, endpoint, attempt, exc)
                if (
                    attempt == 4
                    or (event["http_status"] not in RETRY and event["http_status"] is not None)
                    or not isinstance(exc, requests.RequestException)
                ):
                    self.reject(event)
                    raise
            finally:
                self.log(event)
            time.sleep(delay)

    def race(self, key):
        feeds = {e: self.fetch(e, key) for e in FIELDS if e != "sessions"}
        entries = {r["driver_number"] for r in feeds["drivers"]}
        for endpoint in ("session_result", "pit", "laps", "stints"):
            drivers = {r["driver_number"] for r in feeds[endpoint]}
            if drivers - entries or (endpoint == "session_result" and drivers != entries):
                message = f"Unresolved entries for {key} {endpoint}: {drivers ^ entries}"
                event = dict(
                    self.metadata[(key, endpoint)],
                    stage="join",
                    validation="failed",
                    failure_reason=message,
                )
                self.log(event)
                self.reject(event)
                raise ValueError(message)
        marker = self.base / str(key) / "ready"
        if not marker.exists():
            marker.touch(exist_ok=False)
        LOGGER.info("Validated %d %s", key, {e: len(rows) for e, rows in feeds.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", help="2025 race session key or season")
    parser.add_argument("--resume", help="Continue an interrupted run after checksum verification")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    client = Client(resume=args.resume)
    sessions = client.fetch("sessions")
    keys = list(dict.fromkeys(r["session_key"] for r in sessions if not r.get("is_cancelled")))
    if args.target != "season":
        if not args.target.isdigit() or int(args.target) not in keys:
            parser.error(f"Choose from {keys}")
        keys = [int(args.target)]
    failed = []
    for key in keys:
        try:
            client.race(key)
        except (requests.RequestException, ValueError, TypeError, OSError) as exc:
            LOGGER.error("Held back %s: %s", key, exc)
            failed.append(key)
    if failed:
        raise SystemExit(f"Partial coverage, failed {failed}")


if __name__ == "__main__":
    main()
