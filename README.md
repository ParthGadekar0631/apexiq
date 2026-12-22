# ApexIQ | Race strategy and pit operations

**Parth Gadekar · 2025 Grand Prix season · Local portfolio release**

A team principal has one review slot. Should it go to pit operations, tyre strategy or further evidence collection? This independent simulation uses public timing data. It has no affiliation with Formula 1, the FIA or a team.

**Recommendation — investigate the circumstances behind McLaren’s 16 flagged stops across 14 races.** The review should establish what work took place before attributing delays to the crew. The Suzuka model favors an earlier stop, but its absolute baseline error exceeds the estimated advantage.

[Management memo](docs/executive_memo.md) · [Power BI project](reports/powerbi/ApexIQ.pbip) · [Excel audit](reports/excel/Suzuka.xlsx) · [Evidence pack](docs/business_analysis/README.md) · [Test results](docs/testing/README.md)

![Stationary stop variation by team and calendar round](reports/analysis/operations.png)

## Read the evidence

| Question | Observed result | Reproduction |
|---|---|---|
| How much of the season is represented? | All 24 discovered races, 10 teams, 479 entries, 475 starts, 50 DNFs and 6 DSQs. | [Race coverage](reports/analysis/coverage.csv) and v_overview |
| What counts as slow? | 112 of 702 comparable stops (15.95%) exceeded their own race median by more than 1 s. Median stationary time was 2.70 s and P95 was 8.60 s. | [SQL](sql/decision.sql) · [Review queue](reports/analysis/review.csv) |
| Where did flags recur? | McLaren 16/75 across 14 races. Williams 16/72 across 10 races. These are descriptive comparisons. | [Team summary](reports/analysis/team.csv) |
| Could an earlier stop help? | For Oscar Piastri at Suzuka, lap 18 versus 20 projects +2.006 s over laps 16–25. The modeled baseline was 4.333 s faster than observed. | [Assumptions and alternatives](docs/strategy.md) · [Lap-level audit](reports/analysis/strategy.json) |

**Coverage caution.** 119 of 821 pit records lack stationary timing. Miami has 446 missing completed-lap keys. Barcelona returned 19 entries. Forty-one laps have no unique stint assignment. All race sessions are present, with incomplete measurements in some feeds. [Profiling and bias review](reports/analysis/README.md) explains how these affect comparisons.

## Demonstrate in Power BI Desktop

Open **reports/powerbi/ApexIQ.pbip** from the local project with both sibling folders present. Select **Home → Refresh** if prompted or if cards are blank. The included snapshot loads locally without database credentials. The date in the coverage strip is the successful warehouse load, independent of when Desktop reads the snapshot.

| Race Overview | Pit Operations | Strategy Review |
|---|---|---|
| [![Race overview](reports/screenshots/overview.jpg)](reports/screenshots/overview.jpg) | [![Pit operations](reports/screenshots/pit.jpg)](reports/screenshots/pit.jpg) | [![Strategy review](reports/screenshots/strategy.jpg)](reports/screenshots/strategy.jpg) |
| Select McLaren and check [48 starts and 34 podiums](reports/screenshots/mclaren.jpg). | Select Suzuka then Alpine. Gasly’s 4.8 s stop on lap 24 exceeded the 2.6 s field by 2.2 s. | Select [lap 19](reports/screenshots/lap19.jpg). The sensitivity range spans zero. Lap 20 restores a zero shift. |

Filters are independent by page. If Race Overview opens with 95 starts, clear the saved Ferrari and Racing Bulls selection in Team to see all 475. Change the pit threshold from the default 1.0 s to 0.5 s with Suzuka and all teams selected. The number flagged increases from three to five. The [report guide](reports/powerbi/README.md) documents measures, connections and Desktop checks.

## How the numbers are built

```mermaid
flowchart LR
  A[OpenF1 REST] --> B[Python snapshots and manifests]
  B --> C[PostgreSQL 16]
  C --> D[SQL views]
  C --> E[SciPy pace fits]
  E --> D
  D --> F[Power Query and DAX]
  C --> G[Excel formulas]
  D --> H[Reconciliation]
  F --> H
  G --> H
  H --> I[Management memo]
```

- Requests downloads the race calendar and seven session feeds. A bounded rolling budget and retries protect the API. Schema, digest and join checks guard the transaction for each race.
- Race filters entry. Result, stop, lap and stint facts share the stable entry key. Aggregate facts independently before combining them. Weather and race control stay at session grain. [ERD, lineage and dictionary](docs/architecture.md)
- Starts require DNS false. Podiums require positions 1–3 and no disqualification. DNF and podium rates divide by starts and remain blank with zero starts.
- Use positive stationary seconds and a continuous P95. The race median needs at least ten observations and three teams. Team filters keep that benchmark. Sum positive gaps for excess seconds. These gaps are descriptive. Lane time includes travel and cannot measure net loss on its own.
- The strategy case fits separate same-driver lines to 18 clean medium and 32 clean hard laps. One fixed 20 s pit allowance cancels between schedules. Seven affected laps at ±0.2 s yield +0.606 to +3.406 s. This is a sensitivity range. Traffic, fuel, tyre warm-up, extrapolation and rival reactions limit inference. No finishing position or points are projected.

## Rebuild from PowerShell

Use Python 3.13 and Docker Compose v2. Run commands from this repository. Close the PBIP before regenerating it. A rebuild replaces generated report definitions. Keep hand edits in the generator.

```powershell
py -3.13 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m src.setup
docker compose up -d --wait
.venv/Scripts/python -m src.pipeline fetch
```

The fetch command runs a Suzuka pilot, validates a clean replay, then acquires the season and builds schema, views, strategy, analysis and PBIP. Use one downloader at a time. A new fetch has its own run ID and can reflect source revisions. To repeat the **delivered** run on this machine without making API requests, use the following instead of fetch.

```powershell
.venv/Scripts/python -m src.pipeline replay --run 20261222T041430Z-73902bcf
```

Raw responses stay under ignored data/raw. A checkout elsewhere requires fetch. The local password is generated once in .env. The database listens on 127.0.0.1:15482. To use another dedicated PostgreSQL database, set DATABASE_URL and skip Compose. Run src.verify to build and roll back an isolated clean schema without removing existing volumes.

### Individual stages and checks

| Command following `.venv/Scripts/python -m` | Result |
|---|---|
| `src.warehouse migrate` | Apply [schema](sql/schema.sql) and [views](sql/views.sql) |
| `src.ingestion 10006` then `src.warehouse latest` | Capture and load Suzuka |
| `src.ingestion season` then `src.warehouse latest` | Capture and load every discovered race |
| `src.ingestion season --resume RUN_ID` | Recheck cached responses and continue an interrupted download. Use a new run after invalid source content. |
| `src.verify` | Compare full row fingerprints for the warehouse, clean schema and second import |
| `src.strategy` then `src.analysis` | Regenerate scenario data and seasonal profiles |
| `src.bi` | Rebuild the snapshot. Reopen and refresh in Desktop. Use `src.bi --postgres` for optional direct PostgreSQL imports. |
| `src.excel --native` | Regenerate and test the audit with Windows Excel and the [Codex authoring runtime](reports/excel/README.md). The delivered workbook recalculates in Excel without Codex. |
| `pytest -q` | Run deterministic offline tests with PostgreSQL and the delivered evidence |

```powershell
.venv/Scripts/ruff check src tests reports/powerbi
.venv/Scripts/sqlfluff lint sql
Get-Content sql/decision.sql | docker compose exec -T db psql -U apex apexiq
```

Replace the delivery run in decision.sql after a new acquisition. Refresh and [recapture Desktop evidence](reports/powerbi/README.md) after regenerating the workbook. Archived comparisons are meaningful only for matching runs.

## Release evidence and boundaries

FR01–FR06 and T01–T06 passed local review. **49 pytest cases** passed in the [local recheck](docs/testing/recheck.xml). Three Desktop pages were refreshed and inspected. **54 KPI comparisons** across SQL, native Excel and Power BI passed, within 180 total model checks. Direct PostgreSQL mode has structural checks only. [GitHub Actions](.github/workflows/quality.yml) is configured for offline fixtures. [GitHub Actions run 51137627298](https://github.com/ParthGadekar0631/apexiq/actions/runs/51137627298) passed for the original public commit 03fcbd8. The later validation fixes have only run locally.

[Requirements](ApexIQ_Requirements.md) · [Traceability](docs/business_analysis/functional.md) · [UAT and risks](docs/business_analysis/controls.md) · [Decisions](docs/decision_log.md) · [Tool inventory](docs/tool_inventory.md) · [Status](PROJECT_STATUS.md)

Data comes from [OpenF1 historical endpoints](https://openf1.org/docs/) for personal, non-commercial study under the [published access conditions](https://openf1.org/). The [MIT license](LICENSE) covers original code and documentation. Racing data, extracts and third-party marks retain their respective rights. Review redistribution rights before publishing the embedded snapshot or workbook.

Future work should address missing telemetry evidence, document more exceptions and test pace predictions on held-out races before expanding seasons or introducing points scenarios.
