"""Query the open Desktop model through Excel's MSOLAP provider. Windows only."""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import win32com.client

SCORE = """ROW("run_id", SELECTEDVALUE(Race[run_id]), "selection", SELECTEDVALUE(Entry[team_name], "All"),
    "starts", [Starts], "wins", [Wins], "podiums", [Podiums], "dnfs", [DNFs], "dsqs", [DSQs],
    "podium_rate", [Podium rate], "dnf_rate", [DNF rate], "total", [Stops], "usable", [Usable],
    "median_s", [Median stop], "p95_s", [P95 stop], "lane_s", [Median lane], "benchmark", [Field median],
    "comparable", [Comparable], "slow", [Flagged], "slow_rate", [Slow rate], "excess_s", [Excess], "adjusted_rate", [Adjusted rate])"""
SCENARIO = """ROW("lap", [Proposed lap], "status", [Evidence], "observed", [Observed time],
    "baseline", [Baseline time], "alternative", [Alternative time], "delta", [Time delta],
    "error_s", [Baseline error], "low_s", [Lower bound], "high_s", [Upper bound])"""


def capture(port):
    excel = win32com.client.DispatchEx("Excel.Application")
    excel.DisplayAlerts = False
    book = excel.Workbooks.Add()

    def query(dax):
        sheet = book.Worksheets.Add()
        source = (
            f"OLEDB;Provider=MSOLAP.8;Data Source=localhost:{int(port)};Integrated Security=SSPI;"
        )
        q = sheet.QueryTables.Add(source, sheet.Range("A1"))
        q.CommandType = 4
        q.CommandText = "EVALUATE " + dax
        q.Refresh(False)
        header, *rows = sheet.UsedRange.Value
        return [
            dict(zip([k.split("[")[-1].rstrip("]") for k in header], row, strict=True))
            for row in rows
        ]

    try:
        return {
            "timestamp": datetime.now(UTC).isoformat(),
            "runner": "Desktop tabular engine via Excel MSOLAP",
            "model": query(
                'ROW("coverage",[Coverage],"case",[Case title],"sample",[Sample],"range",[Sensitivity])'
            )[0],
            "session_key": 10006,
            "scores": [
                query(f'CALCULATETABLE({SCORE}, Race[location] = "Suzuka"{team})')[0]
                for team in ["", ', Entry[team_name] = "McLaren"', ', Entry[team_name] = "Alpine"']
            ],
            "limits": query(
                'CALCULATETABLE(SUMMARIZECOLUMNS(Tolerance[seconds], "flags", [Flagged], "rate", [Slow rate]), Race[location] = "Suzuka") ORDER BY Tolerance[seconds]'
            ),
            "defaultScenario": query(SCENARIO)[0],
            "cases": [
                query(f"CALCULATETABLE({SCENARIO}, Strategy[alternative_lap] = {lap})")[0]
                for lap in (17, 18, 19, 20, 21)
            ],
            "timeline": query(
                'SUMMARIZECOLUMNS(Stint[stint_number], Stint[compound], Stint[lap_start], Stint[lap_end], "laps", [Stint length]) ORDER BY Stint[stint_number]'
            ),
        }
    finally:
        book.Close(False)
        excel.Quit()


def verify(data):
    from decimal import Decimal

    from psycopg.rows import dict_row

    from src.warehouse import connect

    checks = []

    def test(source, field, actual, expected, tolerance=0):
        if expected is None or actual is None:
            ok = actual is expected
        elif tolerance:
            ok = abs(float(actual) - float(expected)) <= tolerance
        else:
            ok = actual == expected
        if not ok:
            raise ValueError(f"{source}/{field}: expected {expected}, got {actual}")
        checks.append((source, field))

    with connect() as db, db.cursor(row_factory=dict_row) as cur:
        session = data["session_key"]
        excel = json.loads(Path("reports/excel/comparison.json").read_text(encoding="utf-8"))
        excel_values = {
            (item["team"], item["metric"]): item["actual"]
            for item in excel["comparisons"]
            if item["status"] == "PASS"
        }
        ref = cur.execute(
            "select count(*) as rounds, max(run_id) filter(where session_key=%s) as run_id from dim_race",
            (session,),
        ).fetchone()
        coverage = data["model"]["coverage"].split()
        if not coverage or not coverage[0].isdigit():
            raise ValueError("Refresh ApexIQ in Power BI Desktop before running the checks.")
        test("coverage", "rounds", int(coverage[0]), ref["rounds"])
        test("Excel", "run", excel["run_id"], ref["run_id"])
        test("Excel", "race", excel["session_key"], session)
        test("Excel", "comparisons", len(excel_values), 54)
        test(
            "DAX",
            "selections",
            [row["selection"] for row in data["scores"]],
            ["All", "McLaren", "Alpine"],
        )
        test(
            "DAX",
            "limits",
            [row["seconds"] for row in data["limits"]],
            [0.5, 0.75, 1, 1.25, 1.5, 2, 3],
        )
        for row in data["scores"]:
            name = row["selection"]
            test(name, "run_id", row["run_id"], ref["run_id"])
            team = None if name == "All" else name
            sql = cur.execute(
                "select * from v_scorecard where session_key=%s and team_name is not distinct from %s",
                (session, team),
            ).fetchone()
            for field, expected in sql.items():
                if field in ("session_key", "team_name"):
                    continue
                tolerance = (
                    0.01
                    if field.endswith("_s") or field == "benchmark"
                    else (1e-10 if field.endswith("_rate") else 0)
                )
                test(name, field, row[field], expected, tolerance)
                test(name, field, row[field], excel_values[team or "All teams", field], tolerance)
        for item in data["limits"]:
            threshold = Decimal(str(item["seconds"]))
            sql = cur.execute(
                "select count(*) filter(where gap > %s) as flags,avg((gap>%s)::int) as rate from v_pit where session_key=%s",
                (threshold, threshold, session),
            ).fetchone()
            test(threshold, "flags", item["flags"], sql["flags"])
            test(threshold, "rate", item["rate"], sql["rate"], 1e-10)
        test("default", "lap", data["defaultScenario"]["lap"], 18)
        for lap, case in zip(
            (18, 17, 18, 19, 20, 21), [data["defaultScenario"], *data["cases"]], strict=True
        ):
            if lap == 21:
                test(lap, "delta", case["delta"], None)
                test(lap, "unsupported", case["status"].startswith("Unavailable"), True)
                continue
            sql = cur.execute(
                "select * from v_strategy where session_key=%s and alternative_lap=%s",
                (session, lap),
            ).fetchone()
            test(lap, "lap", case["lap"], lap)
            test(lap, "status", case["status"].startswith(sql["status"]), True)
            for field in (
                "observed",
                "baseline",
                "alternative",
                "delta",
                "error_s",
                "low_s",
                "high_s",
            ):
                test(lap, field, case[field], sql[field], 0.01)
        sql = cur.execute(
            "select stint_number, compound, lap_start, lap_end, lap_end-lap_start+1 as laps from fact_stint where entry_id in (select entry_id from v_strategy where session_key=%s) order by stint_number",
            (session,),
        ).fetchall()
        test("strategy", "timeline", data["timeline"], sql)
    return {
        "checks": len(checks),
        "three_way_metrics": len(excel_values),
        "excel_engine": excel["engine"],
        "test": "T06",
        "requirement": "FR06",
        "status": "PASS",
        "timing_tolerance_s": 0.01,
        "rate_tolerance": 1e-10,
        "count_tolerance": 0,
    }


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    result = capture(sys.argv[1])
    result["verification"] = verify(result)
    Path(sys.argv[2]).write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
