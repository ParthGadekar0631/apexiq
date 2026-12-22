"""Rebuild the independent Suzuka reconciliation from a consistent SQL snapshot."""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from psycopg.rows import dict_row

from src.warehouse import connect

REPORT = Path("reports/excel")


def extract():
    with connect() as db:
        db.execute("set transaction isolation level repeatable read, read only")
        run, digest = db.execute(
            "select run_id, digest from dim_race where session_key=10006"
        ).fetchone()
        results = db.execute("""
            select full_name, team_name, driver_number, position, dns, dnf, dsq
            from dim_entry inner join fact_result using(entry_id)
            where session_key=10006 order by position, driver_number
        """).fetchall()
        stops = db.execute("""
            select full_name, team_name, driver_number, lap_number,
                   extract(epoch from date) / 86400 + 25569,
                   stop_duration, lane_duration, exception_reason
            from dim_entry inner join fact_stop using(entry_id)
            where session_key=10006 order by date, driver_number
        """).fetchall()
        with db.cursor(row_factory=dict_row) as cur:
            rows = cur.execute("""
                select * from v_scorecard where session_key=10006
                and (team_name is null or team_name in ('McLaren','Alpine'))
                order by team_name desc nulls first
            """).fetchall()
    if [row["team_name"] for row in rows] != [None, "McLaren", "Alpine"]:
        raise ValueError("Load Suzuka and verify the team selections first")
    return {"run": run, "digest": digest, "results": results, "stops": stops, "rows": rows}


def node_runtime():
    """Prefer the installed runtime over older cached formula engines."""
    if os.getenv("APEX_NODE_HOME"):
        return Path(os.environ["APEX_NODE_HOME"])
    if os.name == "nt":
        location = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                (
                    "Get-AppxPackage 'OpenAI.CodexPrimaryRuntime*' | "
                    "Sort-Object Version -Descending | "
                    "Select-Object -First 1 -ExpandProperty InstallLocation"
                ),
            ],
            text=True,
            capture_output=True,
            check=True,
        ).stdout.strip()
        if location:
            return Path(location) / "dependencies/node"
    return Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node"


def build(data, native):
    runtime = node_runtime()
    node = runtime / "bin" / ("node.exe" if os.name == "nt" else "node")
    modules = runtime / "node_modules"
    if not node.exists() or not (modules / "@oai/artifact-tool").exists():
        raise RuntimeError(
            "Set APEX_NODE_HOME to the bundled Node directory with @oai/artifact-tool"
        )
    REPORT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        if os.name == "nt":
            subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-Command",
                    "New-Item -ItemType Junction -Path node_modules -Target $env:APEX_MODULES | Out-Null",
                ],
                cwd=work,
                env={**os.environ, "APEX_MODULES": str(modules)},
                check=True,
            )
        else:
            (work / "node_modules").symlink_to(modules, target_is_directory=True)
        shutil.copyfile(Path(__file__).with_suffix(".mjs"), work / "build.mjs")
        (work / "input.json").write_text(json.dumps(data, default=float), encoding="utf8")
        subprocess.run([str(node), "build.mjs"], cwd=work, check=True)
        if os.getenv("APEX_EXCEL_PREVIEWS"):
            for image in work.glob("*.png"):
                shutil.copyfile(image, Path(os.environ["APEX_EXCEL_PREVIEWS"]) / image.name)
        engine = "Artifact Tool"
        output = work / "Suzuka.xlsx"
        if native:
            proc = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-File",
                    str(Path(__file__).with_suffix(".ps1").resolve()),
                    str(output),
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            if proc.returncode:
                raise RuntimeError(proc.stderr)
            engine = proc.stdout.strip()
        evidence = json.loads((work / "comparison.json").read_text())
        evidence.update(
            test="T06",
            requirement="FR06",
            run_id=data["run"],
            digest=data["digest"],
            engine=engine,
            checked_utc=datetime.now(UTC).isoformat(),
        )
        shutil.copyfile(output, REPORT / output.name)
        (REPORT / "comparison.json").write_text(json.dumps(evidence, indent=2) + "\n")
        print(data["run"], engine, evidence["passed"], "SQL comparisons passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", action="store_true", help="Check in Windows Excel as well")
    build(extract(), parser.parse_args().native)
