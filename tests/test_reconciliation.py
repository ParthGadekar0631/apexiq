"""Offline regression on released evidence. Live T06 runs via check_desktop.py."""

import json
from pathlib import Path

import openpyxl


def test_t06_published_evidence():
    desktop = json.loads(Path("reports/powerbi/desktop.json").read_bytes())
    excel = json.loads(Path("reports/excel/comparison.json").read_bytes())
    book = openpyxl.load_workbook("reports/excel/Suzuka.xlsx", read_only=True, data_only=True)
    rows = list(book["Audit"].values)
    assert excel["run_id"] in rows[2][0]
    assert desktop["session_key"] == excel["session_key"] == 10006
    assert rows[4][1] == excel["passed"] == len(excel["comparisons"]) == 54
    assert desktop["verification"]["status"] == "PASS"
    scores = {r["selection"]: r for r in desktop["scores"]}
    for item, row in zip(excel["comparisons"], rows[7:61], strict=True):
        actual = scores["All" if item["team"] == "All teams" else item["team"]]
        assert actual["run_id"] == excel["run_id"]
        metric = item["metric"]
        tol = (
            0.01
            if metric.endswith("_s") or metric == "benchmark"
            else (1e-10 if metric.endswith("_rate") else 0)
        )
        assert row[5] == item["status"] == "PASS"
        for value in (item["actual"], row[2], row[3], actual[metric]):
            assert abs(value - item["expected"]) <= tol
    book.close()
