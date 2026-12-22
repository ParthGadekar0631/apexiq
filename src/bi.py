"""Build ApexIQ's native PBIP from reporting views or emit a connected PostgreSQL project."""

import argparse
import base64
import gzip
import json
import uuid
from pathlib import Path

ROOT = Path("reports/powerbi")
MODEL = ROOT / "ApexIQ.SemanticModel/definition"
REPORT = ROOT / "ApexIQ.Report/definition"
FABRIC = "https://developer.microsoft.com/json-schemas/fabric/"
TYPES = {
    "i": ("int64", "Int64.Type"),
    "d": ("double", "type number"),
    "s": ("string", "type text"),
    "t": ("dateTime", "type datetime"),
    "m": ("decimal", "Currency.Type"),
}
TABLES = {
    "Race": ("dim_race", "session_key round_no location:s date_start:t loaded_at:t run_id:s"),
    "Entry": ("dim_entry", "entry_id session_key driver_number full_name:s team_name:s"),
    "Finish": (
        "v_overview",
        "entry_id position starts wins podiums dnfs dsqs missing_status number_of_laps",
    ),
    "Pit": (
        "v_pit",
        "entry_id date:t lap_number stationary:m lane:m benchmark:m gap:m exception_reason:s",
    ),
    "Stint": ("fact_stint", "entry_id stint_number compound:s lap_start lap_end"),
    "Strategy": (
        "v_strategy",
        "entry_id actual_lap alternative_lap compound_a:s compound_b:s n_a n_b observed:d baseline:d alternative:d delta:d error_s:d low_s:d high_s:d warning:s status:s window_start window_end",
    ),
    "Tolerance": (None, "seconds:m"),
}
RELATIONS = [
    ("Entry", "Race", "session_key"),
    *((t, "Entry", "entry_id") for t in ("Finish", "Pit", "Stint", "Strategy")),
]
INTEGER = "#,0"
SECONDS = "0.000"
PCT = "0.0%"
MEASURES = {
    "Race": {
        "Coverage": (
            'CALCULATE ( COUNTROWS ( Race ) & " rounds   /   " & FORMAT ( MIN ( Race[date_start] ), "dd MMM" ) & " – " & FORMAT ( MAX ( Race[date_start] ), "dd MMM yyyy" ) & "    •    Last load  " & FORMAT ( MAX ( Race[loaded_at] ), "dd MMM yyyy HH:mm" ) & " UTC", REMOVEFILTERS ( Race ) )',
            None,
        ),
    },
    "Finish": {
        **{
            name: (f"SUM ( Finish[{col}] )", INTEGER)
            for name, col in zip(
                ["Starts", "Wins", "Podiums", "DNFs", "DSQs", "Check status"],
                ["starts", "wins", "podiums", "dnfs", "dsqs", "missing_status"],
            )
        },
        "Podium rate": ("DIVIDE ( [Podiums], [Starts] )", PCT),
        "DNF rate": ("DIVIDE ( [DNFs], [Starts] )", PCT),
    },
    "Pit": {
        "Stops": ("COALESCE ( COUNTROWS ( Pit ), 0 )", INTEGER),
        "Usable": ("COALESCE ( COUNT ( Pit[stationary] ), 0 )", INTEGER),
        "Median stop": ("MEDIAN ( Pit[stationary] )", SECONDS),
        "P95 stop": (
            "IF ( [Usable] > 0, PERCENTILEX.INC ( FILTER ( Pit, NOT ISBLANK ( Pit[stationary] ) ), Pit[stationary], 0.95 ) )",
            SECONDS,
        ),
        "Median lane": ("MEDIAN ( Pit[lane] )", SECONDS),
        "Field median": (
            "IF ( HASONEVALUE ( Race[session_key] ), CALCULATE ( MAX ( Pit[benchmark] ), REMOVEFILTERS ( Entry ), TREATAS ( VALUES ( Race[session_key] ), Entry[session_key] ) ) )",
            SECONDS,
        ),
        "Threshold": ("SELECTEDVALUE ( Tolerance[seconds], 1.0 )", "0.00"),
        "Comparable": ("COALESCE ( COUNT ( Pit[gap] ), 0 )", INTEGER),
        "Flagged": (
            "VAR cutoff = [Threshold] RETURN COALESCE ( COUNTROWS ( FILTER ( Pit, NOT ISBLANK ( Pit[gap] ) && Pit[gap] > cutoff ) ), 0 )",
            INTEGER,
        ),
        "Slow rate": ("DIVIDE ( [Flagged], [Comparable] )", PCT),
        "Excess": (
            "SUMX ( FILTER ( Pit, NOT ISBLANK ( Pit[gap] ) ), MAX ( 0, Pit[gap] ) )",
            SECONDS,
        ),
        "Adjusted rate": (
            "CALCULATE ( [Slow rate], KEEPFILTERS ( ISBLANK ( Pit[exception_reason] ) ) )",
            PCT,
        ),
        "Reason": (
            'IF ( [Flagged] > 0, COALESCE ( SELECTEDVALUE ( Pit[exception_reason] ), "Gap above limit" ) )',
            None,
        ),
        "Field note": (
            'IF ( HASONEVALUE ( Race[session_key] ), IF ( ISBLANK ( [Field median] ), "Insufficient data", FORMAT ( [Field median], "0.000" ) & " s" ), "See by race" )',
            None,
        ),
    },
    "Strategy": {
        "Proposed lap": (
            "IF ( ISFILTERED ( Strategy[alternative_lap] ), SELECTEDVALUE ( Strategy[alternative_lap] ), SELECTEDVALUE ( Strategy[actual_lap] ) - 2 )",
            INTEGER,
        ),
        "Case title": (
            'VAR idKey = SELECTEDVALUE ( Strategy[entry_id] ) VAR driver = LOOKUPVALUE ( Entry[full_name], Entry[entry_id], idKey ) VAR raceKey = LOOKUPVALUE ( Entry[session_key], Entry[entry_id], idKey ) RETURN IF ( ISBLANK ( idKey ), "Scenario unavailable", LOOKUPVALUE ( Race[location], Race[session_key], raceKey ) & "   /   " & driver & "   •   Lap " & SELECTEDVALUE ( Strategy[actual_lap] ) & " to " & [Proposed lap] )',
            None,
        ),
        **{
            name: (
                f"VAR pick = [Proposed lap] RETURN IF ( NOT ISBLANK ( pick ), CALCULATE ( SELECTEDVALUE ( Strategy[{col}] ), KEEPFILTERS ( Strategy[alternative_lap] = pick ) ) )",
                SECONDS if col not in ("status", "warning") else None,
            )
            for name, col in {
                "Observed time": "observed",
                "Baseline time": "baseline",
                "Alternative time": "alternative",
                "Time delta": "delta",
                "Baseline error": "error_s",
                "Lower bound": "low_s",
                "Upper bound": "high_s",
                "Availability": "status",
                "Age check": "warning",
            }.items()
        },
        "Sensitivity": (
            'IF ( ISBLANK ( [Time delta] ), "Unavailable", FORMAT ( [Lower bound], "+0.000;-0.000;0" ) & " to " & FORMAT ( [Upper bound], "+0.000;-0.000;0" ) & " s" )',
            None,
        ),
        "Evidence": (
            'IF ( ISBLANK ( [Time delta] ), "Unavailable • select one supported lap", [Availability] & "    /    " & COALESCE ( [Age check], "Within training range" ) )',
            None,
        ),
        "Sample": (
            'IF ( NOT ISBLANK ( [Time delta] ), "Laps  " & SELECTEDVALUE ( Strategy[window_start] ) & "–" & SELECTEDVALUE ( Strategy[window_end] ) & "    /    Clean laps    " & SELECTEDVALUE ( Strategy[compound_a] ) & "  " & SELECTEDVALUE ( Strategy[n_a] ) & "    •    " & SELECTEDVALUE ( Strategy[compound_b] ) & "  " & SELECTEDVALUE ( Strategy[n_b] ) )',
            None,
        ),
        "Stint length": (
            "VAR idKey = SELECTEDVALUE ( Strategy[entry_id] ) RETURN CALCULATE ( SUMX ( Stint, Stint[lap_end] - Stint[lap_start] + 1 ), Stint[entry_id] = idKey )",
            INTEGER,
        ),
    },
}
# DAX measure names cannot duplicate the physical columns of their home table.
MEASURE_TABLE = {
    k: ("Race" if t == "Finish" else t) for t, group in MEASURES.items() for k in group
}


def columns(name):
    return {
        k[0]: k[1] or "i" for item in TABLES[name][1].split() if (k := item.partition(":")[::2])
    }


def pack(rows):
    raw = json.dumps(rows, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    return base64.b64encode(gzip.compress(raw, mtime=0)).decode()


def m_query(name, db):
    view = TABLES[name][0]
    fields = columns(name)
    selected = ", ".join(f'"{k}"' for k in fields)
    source = []
    if not view:
        source.append(
            'Raw = #table({"seconds"}, {{0.5}, {0.75}, {1.0}, {1.25}, {1.5}, {2.0}, {3.0}})'
        )
    elif db is not None:
        expr = ", ".join(
            (
                f"to_char({k} at time zone 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS.US')"
                if t == "t"
                else f"{k}::float8"
                if t in "dm"
                else k
            )
            for k, t in fields.items()
        )
        rows = db.execute(f"select {expr} from public.{view} order by 1,2").fetchall()
        encoded = pack(rows)
        source.extend(
            [
                f'Bytes = Binary.FromText("{encoded}", BinaryEncoding.Base64)',
                "Rows = Json.Document(Binary.Decompress(Bytes, Compression.GZip))",
                f"Raw = Table.FromRows(Rows, {{{selected}}})",
            ]
        )
    else:
        source.extend(
            [
                "Warehouse = PostgreSQL.Database(ServerName, DatabaseName, [CreateNavigationProperties=false])",
                f'Raw = Table.SelectColumns(Warehouse{{[Schema="public", Item="{view}"]}}[Data], {{{selected}}})',
            ]
        )
    timestamps = [
        f'{{"{k}", each if _ is datetimezone then DateTimeZone.RemoveZone(DateTimeZone.ToUtc(_)) else _, type any}}'
        for k, t in fields.items()
        if t == "t"
    ]
    if timestamps:
        source.append("Utc = Table.TransformColumns(Raw, {" + ", ".join(timestamps) + "})")
    transformations = ", ".join(f'{{"{k}", {TYPES[t][1]}}}' for k, t in fields.items())
    step = "Utc" if timestamps else "Raw"
    source.append(f'Typed = Table.TransformColumnTypes({step}, {{{transformations}}}, "en-US")')
    return "let\n\t\t\t\t" + ",\n\t\t\t\t".join(source) + "\n\t\t\tin\n\t\t\t\tTyped"


def write(path, text):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8", newline="\n")


def emit(path, schema, **attrs):
    write(
        path,
        json.dumps(
            {"$schema": FABRIC + schema + "/schema.json", **attrs}, ensure_ascii=False, indent=2
        ),
    )


def model(db):
    emit(
        MODEL.parent / "definition.pbism",
        "item/semanticModel/definitionProperties/1.0.0",
        version="4.0",
        settings={},
    )
    write(MODEL / "database.tmdl", "database\n\tcompatibilityLevel: 1601")
    write(
        MODEL / "model.tmdl",
        "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-US\n\n\tannotation __PBI_TimeIntelligenceEnabled = 0\n\n"
        + "\n".join("ref table " + n for n in TABLES),
    )
    write(
        MODEL / "expressions.tmdl",
        "\n\n".join(
            "expression "
            + n
            + ' = "'
            + s
            + '" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\tannotation PBI_ResultType = Text'
            for n, s in [("ServerName", "127.0.0.1:15482"), ("DatabaseName", "apexiq")]
        ),
    )
    write(
        MODEL / "relationships.tmdl",
        "\n\n".join(
            f"relationship {uuid.uuid5(uuid.NAMESPACE_URL, 'apexiq/' + a)}\n\tfromColumn: {a}.{c}\n\ttoColumn: {b}.{c}\n\tcrossFilteringBehavior: oneDirection"
            for a, b, c in RELATIONS
        ),
    )
    for name in TABLES:
        lines = ["table " + name]
        for group in MEASURES.values():
            for key, (expr, fmt) in group.items():
                if MEASURE_TABLE[key] != name:
                    continue
                lines.append(
                    f"\tmeasure '{key}' = {expr}" + (f"\n\t\tformatString: {fmt}" if fmt else "")
                )
        for k, typ in columns(name).items():
            extra = "\n\t\tisHidden" if k in ("entry_id", "session_key") else ""
            if typ == "t":
                extra += "\n\t\tformatString: yyyy-MM-dd HH:mm:ss"
            if typ == "m":
                extra += "\n\t\tformatString: 0.000"
            lines.append(
                f"\tcolumn '{k}'\n\t\tdataType: {TYPES[typ][0]}{extra}\n\t\tsummarizeBy: none\n\t\tsourceColumn: {k}"
            )
        lines.append(
            f"\tpartition {name} = m\n\t\tmode: import\n\t\tsource =\n\t\t\t{m_query(name, db)}"
        )
        write(MODEL / f"tables/{name}.tmdl", "\n\n".join(lines))


INK = "#12253D"
MUTED = "#415A72"
TEAL = "#00746D"
PAPER = "#FFFFFF"
BG = "#E9EFF5"
ORANGE = "#BC451F"
SCHEMA = "item/report/definition/"


def literal(value):
    if isinstance(value, str):
        value = "'" + value.replace("'", "''") + "'"
    elif isinstance(value, bool):
        value = str(value).lower()
    else:
        value = f"{value}D"
    return {"expr": {"Literal": {"Value": value}}}


def fill(code):
    return {"solid": {"color": literal(code)}}


def props(**kwargs):
    return [{"properties": kwargs}]


def project(field):
    key, _, label = field.partition("|")
    if "." in key:
        table, name = key.split(".")
        kind = "Column"
    else:
        table, name = MEASURE_TABLE[key], key
        kind = "Measure"
    return {
        "field": {kind: {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}},
        "queryRef": table + "." + name,
        "nativeQueryRef": label or name,
        "displayName": label or name,
    }


class Page:
    def __init__(self, n, title):
        self.name = f"{n:020x}"
        self.path = REPORT / "pages" / self.name
        self.seq = 0
        emit(
            self.path / "page.json",
            SCHEMA + "page/2.0.0",
            name=self.name,
            displayName=title,
            displayOption="FitToPage",
            width=1360,
            height=850,
            objects={"background": props(color=fill(BG), transparency=literal(0))},
        )
        self.text(
            (0, 0, 1360, 66),
            f"    APEXIQ      /      2025   GRAND PRIX                 {n:02d}      {title.upper()}",
            21,
            PAPER,
            INK,
            True,
        )
        self.text(
            (0, 810, 1360, 40),
            "     OPENF1    /    PUBLIC RACE DATA                    Independent portfolio simulation     •     Parth Gadekar                    No team affiliation",
            12,
            PAPER,
            INK,
        )

    def add(self, kind, rect, title="", roles=None, objects=None, bg=PAPER, sort=None):
        self.seq += 1
        uid = f"{self.name[-1]}{self.seq:019x}"
        x, y, w, h = rect
        position = {"x": x, "y": y, "width": w, "height": h, "z": self.seq, "tabOrder": self.seq}
        container = {
            "background": props(show=literal(True), color=fill(bg), transparency=literal(0)),
            "title": props(
                show=literal(bool(title)),
                text=literal(title),
                fontColor=fill(MUTED),
                fontSize=literal(12),
                bold=literal(True),
            ),
        }
        visual = {
            "visualType": kind,
            "visualContainerObjects": container,
            "objects": objects or {},
            "drillFilterOtherVisuals": True,
        }
        if roles:
            visual["query"] = {
                "queryState": {
                    role: {"projections": [project(f) for f in fields]}
                    for role, fields in roles.items()
                }
            }
            if sort:
                visual["query"]["sortDefinition"] = {
                    "sort": [{"field": project(sort[0])["field"], "direction": sort[1]}]
                }
        emit(
            self.path / "visuals" / uid / "visual.json",
            SCHEMA + "visualContainer/2.1.0",
            name=uid,
            position=position,
            visual=visual,
        )

    def text(self, rect, content, size=13, color=INK, bg=PAPER, bold=False):
        style = {
            "fontFamily": "Segoe UI",
            "fontSize": f"{size}pt",
            "color": color,
            "fontWeight": "bold" if bold else "normal",
        }
        self.add(
            "textbox",
            rect,
            objects={
                "general": props(
                    paragraphs=[
                        {"textRuns": [{"value": s, "textStyle": style}]}
                        for s in content.splitlines()
                    ]
                )
            },
            bg=bg,
        )

    def slicer(self, x, w, field, title):
        self.add(
            "slicer",
            (x, 80, w, 75),
            title,
            {"Values": [field]},
            {
                "data": props(mode=literal("Dropdown")),
                "header": props(show=literal(False)),
                "selection": props(
                    selectAllCheckboxEnabled=literal(False), singleSelect=literal(False)
                ),
            },
        )

    def card(self, rect, field, title="", size=23, color=TEAL):
        self.add(
            "card",
            rect,
            title,
            {"Values": [field]},
            {
                "labels": props(
                    color=fill(color), fontSize=literal(size), labelDisplayUnits=literal(0)
                ),
                "categoryLabels": props(show=literal(False)),
            },
        )

    def row(self, fields):
        width = 1320 / len(fields)
        for i, (field, title) in enumerate(fields):
            self.card(
                (25 + i * width, 169, width - 10, 100),
                field,
                title,
                19 if field == "Field note" else 24,
                ORANGE if field in ("Slow rate", "DNF rate", "Baseline error") else TEAL,
            )

    def table(self, rect, title, *fields, sort=None):
        self.add(
            "tableEx",
            rect,
            title,
            {"Values": fields},
            {
                "columnHeaders": props(
                    fontColor=fill(PAPER), backColor=fill(INK), fontSize=literal(11)
                ),
                "values": props(fontColorPrimary=fill(INK), fontSize=literal(11)),
                "total": props(totals=literal(False)),
                "grid": props(rowPadding=literal(5)),
            },
            sort=sort,
        )

    def chart(self, rect, kind, title, category, *values, sort=None):
        palette = props(defaultColor=fill(TEAL))
        if kind == "lineChart":
            palette = [
                {
                    "selector": {"metadata": project(metric)["queryRef"]},
                    "properties": {"fill": fill(code)},
                }
                for metric, code in zip(values, (TEAL, ORANGE), strict=True)
            ]
        self.add(
            kind,
            rect,
            title,
            {"Category": [category], "Y": values},
            {"dataPoint": palette},
            sort=sort,
        )

    def filters(self):
        self.slicer(25, 265, "Race.location|Grand Prix", "Grand Prix")
        self.slicer(302, 285, "Entry.team_name|Team", "Team")


def report():
    emit(
        ROOT / "ApexIQ.pbip",
        "pbip/pbipProperties/1.0.0",
        version="1.0",
        artifacts=[{"report": {"path": "ApexIQ.Report"}}],
        settings={"enableAutoRecovery": True},
    )
    emit(
        REPORT.parent / "definition.pbir",
        "item/report/definitionProperties/2.0.0",
        version="4.0",
        datasetReference={"byPath": {"path": "../ApexIQ.SemanticModel"}},
    )
    emit(REPORT / "version.json", SCHEMA + "versionMetadata/1.0.0", version="2.0.0")
    emit(
        REPORT / "report.json",
        SCHEMA + "report/2.0.0",
        themeCollection={},
        settings={"useStylableVisualContainerHeader": True, "useEnhancedTooltips": True},
    )
    order = [f"{i:020x}" for i in range(1, 4)]
    emit(
        REPORT / "pages/pages.json",
        SCHEMA + "pagesMetadata/1.0.0",
        pageOrder=order,
        activePageName=order[0],
    )
    p = Page(1, "Race Overview")
    p.filters()
    p.card((600, 80, 735, 75), "Coverage", "Warehouse coverage", 13, INK)
    p.row(
        [
            ("Starts", "Starts"),
            ("Wins", "Wins"),
            ("Podiums", "Podiums"),
            ("Podium rate", "Podium rate"),
            ("DNFs", "DNFs"),
            ("DNF rate", "DNF rate"),
            ("DSQs", "DSQs"),
        ]
    )
    p.chart(
        (25, 283, 820, 227),
        "lineChart",
        "Podium and DNF rates by round",
        "Race.round_no|Round",
        "Podium rate",
        "DNF rate",
        sort=("Race.round_no", "Ascending"),
    )
    p.chart(
        (858, 283, 477, 227),
        "barChart",
        "Wins by team",
        "Entry.team_name|Team",
        "Wins",
        sort=("Wins", "Descending"),
    )
    p.table(
        (25, 524, 1310, 272),
        "Race results   /   Check status marks incomplete result flags",
        "Race.round_no|Round",
        "Race.location|Race",
        "Entry.team_name|Team",
        "Entry.full_name|Driver",
        "Finish.position|Finish",
        "Finish.number_of_laps|Laps",
        "Starts",
        "Wins",
        "Podiums",
        "DNFs",
        "DSQs",
        "Check status",
        sort=("Race.round_no", "Ascending"),
    )
    p = Page(2, "Pit Operations")
    p.filters()
    p.slicer(599, 307, "Tolerance.seconds|Seconds", "Gap limit (s)   /   Default 1.0")
    p.card((918, 80, 417, 75), "Adjusted rate", "Slow rate excluding documented cases", 16, INK)
    p.row(
        [
            ("Median stop", "Median stop (s)"),
            ("P95 stop", "P95 (s)"),
            ("Usable", "Usable"),
            ("Stops", "Total stops"),
            ("Median lane", "Median lane (s)"),
            ("Field note", "Field (s)"),
            ("Slow rate", "Slow rate"),
            ("Excess", "Excess (s)"),
        ]
    )
    p.chart(
        (25, 283, 565, 235),
        "barChart",
        "Share above the limit by team",
        "Entry.team_name|Team",
        "Slow rate",
        sort=("Slow rate", "Descending"),
    )
    p.table(
        (602, 283, 733, 235),
        "Race medians and comparable samples",
        "Race.location|Race",
        "Field median|Field (s)",
        "Median stop|Stop (s)",
        "Comparable",
        "Flagged",
        "Slow rate",
        sort=("Flagged", "Descending"),
    )
    p.table(
        (25, 532, 1310, 214),
        "Flagged stops   /   Gap strictly above the selected limit",
        "Race.location|Race",
        "Entry.team_name|Team",
        "Entry.full_name|Driver",
        "Pit.lap_number|Lap",
        "Pit.stationary|Stop (s)",
        "Pit.benchmark|Field (s)",
        "Pit.gap|Gap (s)",
        "Pit.lane|Lane (s)",
        "Reason",
        "Pit.date|UTC",
        sort=("Pit.gap", "Descending"),
    )
    p.text(
        (25, 758, 1310, 38),
        "  Field requires 10 valid stops from 3 teams. Lane time includes travel. A gap alone cannot establish crew fault or a recoverable saving.",
        12,
        MUTED,
    )
    p = Page(3, "Strategy Review")
    p.slicer(25, 317, "Strategy.alternative_lap|Lap", "Stop lap   /   Default two earlier")
    p.card((354, 80, 981, 75), "Case title", "Driver and proposed timing", 17, INK)
    p.row(
        [
            ("Observed time", "Observed (s)"),
            ("Baseline time", "Baseline (s)"),
            ("Alternative time", "Alternative (s)"),
            ("Time delta", "Delta (s)"),
            ("Baseline error", "Baseline error (s)"),
        ]
    )
    p.card((25, 283, 669, 82), "Sample", "Pace samples by compound", 14, INK)
    p.card((706, 283, 629, 82), "Sensitivity", "Sensitivity   /   ±0.2 s per affected lap", 17)
    p.table(
        (25, 379, 643, 163),
        "Observed stint timeline   /   inclusive lap bounds",
        "Stint.stint_number|Stint",
        "Stint.compound|Compound",
        "Stint.lap_start|From lap",
        "Stint.lap_end|Through lap",
        "Stint length|Laps",
        sort=("Stint.stint_number", "Ascending"),
    )
    p.table(
        (680, 379, 655, 163),
        "Scenario detail   /   Select one lap above",
        "Strategy.alternative_lap|Lap",
        "Strategy.delta|Delta (s)",
        "Strategy.low_s|Low (s)",
        "Strategy.high_s|High (s)",
        "Strategy.status|Status",
        sort=("Strategy.alternative_lap", "Ascending"),
    )
    p.card((25, 556, 1310, 79), "Evidence", "Availability and tyre age extrapolation", 14, ORANGE)
    p.text(
        (25, 649, 643, 147),
        "  Reading the estimate\n  Positive delta favors the alternative. If the interval spans\n  zero, the preferred timing can change. Baseline error\n  equals modeled baseline minus observed time.",
        14,
        INK,
    )
    p.text(
        (680, 649, 655, 147),
        "  Model boundaries\n  Same compounds, stop count, window and 20 s pit loss.\n  Fuel load, traffic, warm-up and rival responses can shift\n  pace. The model cannot predict positions or points.",
        14,
        INK,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--postgres",
        action="store_true",
        help="Use PostgreSQL Power Query imports instead of an embedded local extract",
    )
    if parser.parse_args().postgres:
        model(None)
    else:
        from src.warehouse import connect

        with connect() as db:
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            model(db)
    report()
