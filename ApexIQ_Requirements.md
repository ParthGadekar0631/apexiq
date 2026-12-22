# ApexIQ | F1 race strategy and pit operations

Project requirements • Version 1.0 • December 21, 2026

Project owner: Parth Gadekar | Repository: apexiq-f1-analytics

## 01 / Business decision

A team principal has one post-race review slot. Should the team investigate inconsistent pit stops, review the timing of a tyre change, or collect better evidence first? ApexIQ will help an analyst make and defend that recommendation using public 2025 Grand Prix data.

This is an independent portfolio simulation. The stakeholder requests, thresholds and approval process below are proposed project rules. No team has supplied internal data or endorsed the analysis.

### Who needs what?

| Stakeholder | Question | Evidence for the decision |
|---|---|---|
| Team principal | Which issue deserves review first? | One-page recommendation with evidence, limitations and a next step. |
| Pit operations lead | Are slow stops isolated or recurring? | Race-level benchmarks, sample sizes and a list of stops to inspect. |
| Race strategist | Could an earlier stop have saved time? | One reproducible scenario with assumptions and a sensitivity range. |
| Data reviewer | Can I reproduce the figures? | Source manifest, SQL views, independent Excel check and test log. |

### Release boundary

The first release covers all teams in 2025 Grand Prix races. Exclude sprints, practice and qualifying. Begin with one complete race, validate the joins and then expand to the season. If coverage is incomplete, label the release with the races actually loaded.

The 34-hour target includes three Power BI pages, a PostgreSQL model, one strategy case, a compact BA evidence pack and a management memo. The release must work without paid data subscriptions.

### Definition of success

A reviewer can reproduce a flagged pit stop from raw records, reconcile the dashboard to SQL and explain why a proposed strategy might fail. A finding of insufficient evidence is acceptable.

---

## 02 / Requirements and workflow

### Current and proposed process

In the simulated current process, the analyst compares race results and pit timings manually. A long trip through the pit lane can be mistaken for a slow tyre change. The proposed process keeps the two measures separate and sends exceptional records to review.

After each race, the analyst loads results, tests record quality and calculates benchmarks. Operations reviews flagged stops. The strategist tests one alternative. The team principal records the decision and the reason. Failed checks return to the analyst before publication.

### Release requirements

| ID | User need | Acceptance condition |
|---|---|---|
| FR01 | As an analyst, I need repeatable imports. | Load one race twice. Business keys, row counts and calculated totals stay unchanged for identical input. |
| FR02 | As team principal, I need comparable results. | Race and team filters update wins, podiums, starts and DNFs. A detail table explains the totals. |
| FR03 | As operations lead, I need a fair comparison. | Show stationary and lane times separately. Selecting a team preserves the same-race field benchmark. |
| FR04 | As operations lead, I need to inspect outliers. | A flagged row shows race, driver, lap, duration, benchmark, gap and review reason. |
| FR05 | As strategist, I need a timing comparison. | Enter a feasible earlier stop. Display observed and modeled times, assumptions and a sensitivity range. |
| FR06 | As reviewer, I need traceable results. | Each requirement maps to a test. The memo links each headline claim to a view, filter and run ID. |

### Change control

Log proposed changes with the request, rationale, affected measures, owner and test impact. Example: including sprint races requires a new session filter, revised denominators and a rerun of comparisons. Keep it outside version 1 unless the scope is deliberately revised.

---

## 03 / Data sources and model

Use the OpenF1 historical REST API at https://api.openf1.org/v1/ with Python, requests and pandas. Start with sessions?year=2025&session_name=Race. Use each returned session_key for related downloads. Retain the original JSON locally.

| Endpoint | Record grain and key | Fields needed |
|---|---|---|
| sessions | One session per session_key | meeting_key, location, date_start, year, session_name |
| drivers | Session and driver_number | full_name, team_name |
| session_result | Session and driver_number | position, dnf, dns, dsq, number_of_laps |
| pit | Session, driver and UTC date | lap_number, stop_duration, lane_duration |
| laps | Session, driver and lap_number | lap_duration, date_start, is_pit_out_lap |
| stints | Session, driver and stint_number | compound, lap_start, lap_end, tyre_age_at_start |
| race_control | One message per source record | date, category, flag, message, lap_number |
| weather | One sample per session and date | rainfall, track_temperature |

### Warehouse design

Create dim_race keyed by session_key and dim_entry keyed by session_key plus driver_number. Assign each entry a stable entry_id. Link dim_race to dim_entry and dim_entry to fact_result, fact_stop, fact_lap and fact_stint. Use single-direction filters. Keep race control and weather as session-level context.

Assign each lap to at most one stint using inclusive lap boundaries for the same entry. Review overlaps. Aggregate stops by entry before joining to results. Never multiply a driver's result by their lap count. Check pit lap numbering against the stint transition before modeling.

### Refresh contract

Store run ID, endpoint, parameters, fetch time, status, row count and checksum. Retry temporary errors with bounded backoff. Keep the previous successful version if a required feed fails. Use UTC timestamps and seconds throughout. Preserve nulls. Quarantine conflicting keys and unresolved entries with reasons.

Source reference: https://openf1.org/docs/ — endpoint names and field definitions checked December 21, 2026. Confirm actual coverage during ingestion.

---

## 04 / KPI definitions and reporting

### Measurement rules

| Metric | Calculation and exceptions |
|---|---|
| Starts and DNFs | Count distinct entries with dns=false. Count dnf=true among starters. Divide DNFs by starts. Show DSQs separately and flag missing status values. |
| Wins and podiums | Count starters with a recorded position of 1 or 1–3 respectively, excluding disqualifications. Podium rate uses starts as the denominator. |
| Stationary time | Use positive stop_duration values in seconds. Show the median and continuous 95th percentile. Report usable and total stop counts. |
| Pit lane duration | Use positive lane_duration values. This includes travel through the lane. Never substitute it for stationary time or net race time lost. |
| Field benchmark | Median eligible stationary time across all teams in the same race. Require at least 10 valid observations from at least three teams. Otherwise show insufficient data. |
| Slow-stop rate | Flag stops strictly more than 1.0 second above the race benchmark. Divide flagged stops by eligible stops with a valid benchmark. Expose the threshold as a parameter. |
| Excess seconds | Sum max(0, stationary time − race benchmark) for eligible stops. This describes a gap, not a guaranteed saving. |

Retain outliers for review. A stop can include damage repairs or a penalty. Tag known incidents and show a separate comparison excluding documented exceptions. Do not infer crew fault from duration alone. Show blank for a zero denominator and round only for display.

### Three Power BI pages

1. Race overview — Team and race filters, podium and DNF rates, trend by round and a driver table. Show the coverage period and latest successful refresh.
2. Pit operations — Median and P95, sample counts, benchmark gaps, stop-level details and a threshold control. Provide labels as well as color.
3. Strategy review — Stint timeline, available lap samples, observed versus alternative time, sensitivity range and limitations. Disable unsupported scenarios.

Create SQL reporting views for the three pages. Use Power Query for types and loading. Use DAX for filter-aware ratios. Cross-check one race and two team selections in Excel.

---

## 05 / Strategy scenario and validation

### One decision to model

Select a dry race with a clear tyre change and a stable green-flag period. Consider moving a stop from lap p to lap p−2. Hold the compounds, number of stops and pit loss constant. Compare the same lap window in both scenarios. Reject any proposed stop outside the original stint.

1. Exclude the first lap, in-laps, out-laps, missing timings and disrupted laps from the pace sample. Inspect race-control and weather records. Record exclusions and the remaining sample size.
2. For each compound, estimate lap time against tyre age using a simple linear fit on the same driver's clean laps. Require at least five clean laps per compound. If coverage is inadequate, select another race or mark the scenario unavailable.
3. Predict both schedules over the same window using identical pit assumptions. Report modeled baseline minus modeled alternative in seconds. Show the actual observed window separately and report baseline error. Flag tyre ages outside the training range.
4. Vary the alternative pace by ±0.2 seconds per affected lap as a sensitivity assumption. Report whether the conclusion changes. Traffic, fuel load, tyre warm-up and rival reactions limit interpretation. Do not convert this estimate directly into points.

### Acceptance tests

| Test | Requirement | Fixture or procedure and expected result |
|---|---|---|
| T01 | FR01 | Import the same snapshot twice. No new fact rows or changed totals. |
| T02 | FR02 | Four entries include one DNS, one DNF, a winner and a fourth-place finisher. Expect three starts, one podium and one DNF. |
| T03 | FR03 | A stop has lane time 22 s and missing stationary time. Keep 22 s only in lane metrics. Team filters must preserve the field median. |
| T04 | FR04 | With a valid 2.5 s benchmark, 3.5 s is unflagged and 3.6 s is flagged at the default threshold. |
| T05 | FR05 | With no lap shift, modeled difference is zero. Reject insufficient samples and invalid stop laps. |
| T06 | FR06 | Reproduce three filtered views. Counts must match exactly and timing differences must be within 0.01 s. |

These are synthetic test fixtures. Record actual results, evidence, tester, run ID and pass, fail or blocked status when executed.

---

## 06 / Build plan and delivery

### Proposed 34-hour schedule

| Date | Hours | Work and deliverable |
|---|---|---|
| Dec 21 | 2 | Select a race, confirm endpoint fields and capture the first raw snapshot. |
| Dec 22 | 2 | Create PostgreSQL keys, import scripts and duplicate checks. |
| Dec 23 | 2 | Expand to the season, record gaps and reconcile one race in Excel. |
| Dec 24 | 2 | Draw current and proposed flows. Confirm KPI rules and write the test log. |
| Dec 25 | 6 | Build reporting views, Power BI relationships, overview and pit pages. |
| Dec 26 | 6 | Review anomalies, prepare clean laps and build the timing comparison. |
| Dec 27 | 6 | Complete the strategy page, sensitivity analysis and executive memo. |
| Dec 28 | 2 | Rebuild from a clean database. Run ingestion and performance checks. |
| Dec 29 | 2 | Execute UAT, log defects, retest fixes and document remaining risks. |
| Dec 30 | 2 | Prepare README, screenshots, setup instructions and evidence links. |
| Dec 31 | 2 | Demonstrate the decision, review limitations and record release status. |

### Repository handoff

README.md explains the business question, prerequisites, commands and limitations. Keep ingestion and modeling in src/, schema and views in sql/, automated checks in tests/, and Power BI, Excel and screenshots in reports/. Store workflow diagrams, KPI rules, UAT evidence and the one-page memo in docs/. Exclude credentials and local caches from Git.

### Release gate and backlog

Release when T01–T06 pass, every missing race is disclosed and a reviewer can reproduce the headline findings. If blocked, label the work a partial prototype and publish only verified outputs. The memo must state the decision, evidence, competing explanation, proposed action, owner and follow-up metric.

Later releases may add driver comparisons, additional seasons, points scenarios, a synthetic investment model, Snowflake, dbt or a Streamlit interface. Prioritize them only after the core report is reproducible.
