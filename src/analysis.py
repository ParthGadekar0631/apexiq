"""Build season evidence from the same PostgreSQL snapshot as the report."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.warehouse import connect

OUT = Path("reports/analysis")


def frame(db, sql):
    cur = db.execute(sql)
    return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])


def chart(teams, score):
    fig, (left, right) = plt.subplots(
        1, 2, figsize=(13, 5.8), gridspec_kw={"width_ratios": [1, 1.3]}
    )
    fig.subplots_adjust(left=0.13, right=0.97, wspace=0.29, top=0.75, bottom=0.2)
    fig.text(
        0.025,
        0.91,
        "APEXIQ    /    2025 GRAND PRIX                                          PIT OPERATIONS",
        color="#006d65",
        weight="bold",
    )
    fig.text(
        0.025, 0.82, "Stationary time and slow stops", fontsize=22, weight="bold", color="#16253b"
    )
    for ax in (left, right):
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, colors="#34465a")
        ax.set_axisbelow(True)
    left.set_title("Flags per 100 comparable stops", loc="left", pad=12)
    left.grid(axis="x", color="#e2eaef")
    left.barh(teams.team_name, teams.rate * 100, color="#06786c", height=0.6)
    for i, t in enumerate(teams.itertuples()):
        left.text(t.rate * 100 + 0.3, i, f"{t.flags}/{t.comparable}", va="center", fontsize=9)
    left.set_xlim(0, teams.rate.max() * 125 + 1)
    right.set_title("Seconds by race round", loc="left", pad=12)
    right.grid(axis="y", color="#e2eaef")
    for metric, label, color in [
        ("p95_s", "95th percentile", "#b24723"),
        ("median_s", "Field median", "#06786c"),
    ]:
        right.plot(score.round_no, score[metric], marker="o", ms=4, label=label, color=color)
    right.set_xticks([1, 4, 8, 12, 16, 20, 24])
    right.legend(loc="best", frameon=False)
    fig.text(
        0.025,
        0.064,
        "Flag if stationary time exceeds the same-race median by more than 1 s. Labels show flagged / comparable. Exceptions retained.",
        fontsize=10,
    )
    fig.text(
        0.025,
        0.025,
        "Source   OpenF1   /   v_pit and v_scorecard   •   Personal portfolio simulation   •   Missing stationary times excluded",
        color="#415465",
        fontsize=9,
    )
    fig.savefig(OUT / "operations.png", dpi=150)
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    with connect() as db:
        db.execute("set transaction isolation level repeatable read read only")
        coverage = frame(db, Path("sql/coverage.sql").read_text())
        score = frame(
            db,
            "select r.round_no,r.location,r.run_id,s.* from v_scorecard s join dim_race r using(session_key) order by 1,5",
        )
        pit = frame(
            db,
            "select r.round_no,r.location,r.run_id,p.* from v_pit p join dim_race r using(session_key) order by 1,p.date",
        )
        results = frame(
            db, "select sum(starts),sum(wins),sum(podiums),sum(dnfs),sum(dsqs) from v_overview"
        )
        profile = []
        for table in (
            "dim_race",
            "dim_entry",
            "fact_result",
            "fact_stop",
            "fact_stint",
            "fact_lap",
            "race_control",
            "weather",
        ):
            raw = frame(db, "select * from " + table)
            profile.extend((table, col, len(raw), int(raw[col].isna().sum())) for col in raw)
        overlaps = frame(
            db,
            """select a.entry_id,a.stint_number,b.stint_number as other,a.lap_end,b.lap_start
            from fact_stint a join fact_stint b on a.entry_id=b.entry_id and a.stint_number<b.stint_number
            and a.lap_end>=b.lap_start and a.lap_start<=b.lap_end order by 1,2""",
        )
    events = []
    for run in coverage.run_id.unique():
        events.extend(map(json.loads, Path(f"data/manifests/{run}.jsonl").read_text().splitlines()))
    pd.DataFrame(events).to_json(OUT / "manifest.jsonl", orient="records", lines=True)
    for c in ["stationary", "lane", "gap", "excess"]:
        pit[c] = pd.to_numeric(pit[c])
    pit["flag"] = pit.flagged.eq(True)
    teams = pit.groupby("team_name").agg(
        total=("entry_id", "size"),
        usable=("stationary", "count"),
        median_s=("stationary", "median"),
        p95_s=("stationary", lambda s: s.quantile(0.95)),
        lane_median_s=("lane", "median"),
        comparable=("gap", "count"),
        flags=("flag", "sum"),
        excess_s=("excess", lambda s: s.sum(min_count=1)),
        std_s=("stationary", "std"),
        max_s=("stationary", "max"),
    )
    teams["rate"] = teams["flags"] / teams.comparable.replace(0, float("nan"))
    teams["races_with_flags"] = (
        pit[pit.flag].groupby("team_name").session_key.nunique().reindex(teams.index, fill_value=0)
    )
    teams = teams.reset_index().sort_values("rate")
    distributions = (
        pit[["stationary", "lane", "gap"]]
        .describe(percentiles=[0.25, 0.50, 0.75, 0.90, 0.95, 0.99])
        .rename_axis("stat")
        .reset_index()
    )
    for name, df in {
        "coverage": coverage,
        "team": teams,
        "race_team": score,
        "distribution": distributions,
        "field_profile": pd.DataFrame(profile, columns=["table", "column", "rows", "nulls"]),
        "overlaps": overlaps,
        "review": pit[pit.flag | pit.exception_reason.notna()].sort_values("gap", ascending=False),
    }.items():
        df.to_csv(OUT / f"{name}.csv", index=False)
    chart(teams, score[score.team_name.isna()])
    print(
        coverage.sum(numeric_only=True),
        results.values,
        teams.to_string(index=False),
        distributions,
        sep="\n",
    )
    print(
        "Duplicates",
        sum(e.get("exact_duplicates", 0) for e in events),
        "Missing sessions",
        sorted(
            {
                s["session_key"]
                for s in json.loads(
                    Path(f"data/raw/{max(coverage.run_id)}/sessions.json").read_text()
                )
            }
            - set(coverage.session_key)
        ),
    )


if __name__ == "__main__":
    main()
